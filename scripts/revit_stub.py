# Fake Autodesk.Revit.DB (and System) module to exercise the REVIT, REVIT MEASURE and DOCUMENT blocks of
# ivaldi_shapes.py outside Revit: it records the calls (curves, planes, parameters, transactions) instead of building.
# It is deliberately strict where Revit is: no operators on XYZ (pythonnet does not always bind them),
# creation and Regenerate forbidden outside a transaction, simulated commit failures.
# It does not prove that Revit will accept the geometry (see pitfalls.md).
import fnmatch
import io
import math
import os
import sys
import time
import types

FT = 304.8


class ModificationOutsideTransactionException(Exception):
    pass


def _need_tx(doc, what):
    if not doc.IsModifiable:
        raise ModificationOutsideTransactionException("%s outside a transaction" % what)


class XYZ(object):
    """No __add__ / __mul__: only the API methods (Add, Subtract, Multiply...)."""

    def __init__(self, x=0.0, y=0.0, z=0.0):
        self.X, self.Y, self.Z = float(x), float(y), float(z)

    def Add(self, o): return XYZ(self.X + o.X, self.Y + o.Y, self.Z + o.Z)
    def Subtract(self, o): return XYZ(self.X - o.X, self.Y - o.Y, self.Z - o.Z)
    def Multiply(self, k): return XYZ(self.X * k, self.Y * k, self.Z * k)
    def Negate(self): return self.Multiply(-1.0)
    def DotProduct(self, o): return self.X * o.X + self.Y * o.Y + self.Z * o.Z
    def GetLength(self): return math.sqrt(self.DotProduct(self))
    def DistanceTo(self, o): return self.Subtract(o).GetLength()

    def CrossProduct(self, o):
        return XYZ(self.Y * o.Z - self.Z * o.Y, self.Z * o.X - self.X * o.Z, self.X * o.Y - self.Y * o.X)

    def Normalize(self):
        n = self.GetLength()
        return XYZ(self.X / n, self.Y / n, self.Z / n)

    def mm(self): return (round(self.X * FT, 6), round(self.Y * FT, 6), round(self.Z * FT, 6))
    def __repr__(self): return "XYZ%r" % (self.mm(),)


XYZ.BasisX, XYZ.BasisY, XYZ.BasisZ, XYZ.Zero = XYZ(1, 0, 0), XYZ(0, 1, 0), XYZ(0, 0, 1), XYZ(0, 0, 0)


class ElementId(object):
    _next = [1000]

    def __init__(self, v=None):
        if v is None:
            ElementId._next[0] += 1
            v = ElementId._next[0]
        self.Value = int(v)

    def __eq__(self, o): return isinstance(o, ElementId) and o.Value == self.Value
    def __hash__(self): return self.Value


class _Enum(object):
    def __init__(self, *names):
        for n in names:
            setattr(self, n, n)


BuiltInParameter = _Enum("ELEM_REFERENCE_NAME", "MATERIAL_ID_PARAM", "FAMILY_ELEM_SUBCATEGORY", "EXTRUSION_START_PARAM",
                         "EXTRUSION_END_PARAM", "BLEND_END_PARAM")
ProfilePlaneLocation = _Enum("Start", "End")
ViewDetailLevel = _Enum("Coarse", "Medium", "Fine")
BuiltInCategory = _Enum("OST_GenericModel")
FailureSeverity = _Enum("Warning", "Error", "DocumentCorruption")
FailureProcessingResult = _Enum("Continue", "ProceedWithRollBack", "ProceedWithCommit")
FamilySource = _Enum("Family", "Project")
SpecTypeId = types.SimpleNamespace(Reference=types.SimpleNamespace(Material="material"), Length="length")


class TransactionStatus(object):
    Started, Committed, RolledBack = "Started", "Committed", "RolledBack"


class IFailuresPreprocessor(object): pass
class IFamilyLoadOptions(object): pass


class Parameter(object):
    def __init__(self, value=None):
        self.value = value

    def Set(self, v): self.value = v; return True
    def AsInteger(self): return int(self.value)


class Element(object):
    def __init__(self, doc=None, **params):
        self.Id = ElementId()
        self.Document = doc
        self.params = dict((k, Parameter(v)) for k, v in params.items())

    def get_Parameter(self, bip): return self.params.get(bip)
    def GetType(self): return types.SimpleNamespace(Name=type(self).__name__)


class Plane(object):
    def __init__(self, normal, origin):
        self.Normal, self.Origin = normal.Normalize(), origin

    @staticmethod
    def CreateByNormalAndOrigin(n, o): return Plane(n, o)


class Level(Element):
    def __init__(self, doc, name, elevation=0.0):
        Element.__init__(self, doc)
        self.Name, self.Elevation = name, elevation

    def plane(self): return Plane(XYZ.BasisZ, XYZ(0, 0, self.Elevation))


class ReferencePlane(Element):
    def __init__(self, doc, name, normal, origin, role=14):
        Element.__init__(self, doc, ELEM_REFERENCE_NAME=role)
        self.Name, self._plane = name, Plane(normal, origin)

    def GetPlane(self): return self._plane
    def plane(self): return self._plane


class SketchPlane(Element):
    def __init__(self, doc, plane, host=None):
        Element.__init__(self, doc)
        self._plane, self.host = plane, host

    def GetPlane(self): return self._plane

    @staticmethod
    def Create(doc, ref):
        _need_tx(doc, "SketchPlane.Create")
        if isinstance(ref, Plane):
            sp = SketchPlane(doc, ref)
        else:
            host = doc.GetElement(ref)
            sp = SketchPlane(doc, host.plane(), host)
        doc.log.append(("SketchPlane", sp.host.Name if sp.host is not None else "plane"))
        return sp


def _on_plane(pts, plane, what):
    """Revit refuses a sketch curve outside its plane."""
    for p in pts:
        if abs(p.Subtract(plane.Origin).DotProduct(plane.Normal)) > 1e-7:
            raise ValueError("%s: point %r outside the sketch plane" % (what, p))


class Line(object):
    def __init__(self, a, b): self.kind, self.pts = "L", (a, b)

    @staticmethod
    def CreateBound(a, b):
        if a.DistanceTo(b) < 1e-9:
            raise ValueError("Line.CreateBound: coincident points")
        return Line(a, b)


class Arc(object):
    def __init__(self, a, b, m): self.kind, self.pts = "A", (a, b, m)

    @staticmethod
    def Create(a, b, m): return Arc(a, b, m)


class _Array(object):
    def __init__(self): self.items = []
    def Append(self, x): self.items.append(x)
    def __iter__(self): return iter(self.items)

    @property
    def Size(self): return len(self.items)


class CurveArray(_Array): pass
class CurveArrArray(_Array): pass
class CurveLoop(_Array): pass
class CombinableElementArray(_Array): pass


class Material(Element):
    def __init__(self, doc, name):
        Element.__init__(self, doc)
        self.Name = name

    @staticmethod
    def Create(doc, name):
        _need_tx(doc, "Material.Create")
        m = Material(doc, name)
        doc.add(m)
        return m.Id


class Options(object):
    DetailLevel = "Fine"


class Solid(object): pass
class GeometryInstance(object): pass
class PlanarFace(object): pass
class GeomCombination(Element): pass


class GenericForm(Element):
    def __init__(self, doc, kind, solid, sp, loops, **extra):
        Element.__init__(self, doc, MATERIAL_ID_PARAM=None, FAMILY_ELEM_SUBCATEGORY=None)
        if not solid:   # a void has neither material nor subcategory
            del self.params["MATERIAL_ID_PARAM"]
            del self.params["FAMILY_ELEM_SUBCATEGORY"]
        self.kind, self.IsSolid, self.sketch, self.loops, self.extra = kind, solid, sp, loops, extra

    def get_Geometry(self, opt): return []
    def get_BoundingBox(self, view): return None


class _FamilyCreate(object):
    def __init__(self, doc): self.doc = doc

    def _form(self, kind, solid, sp, loops, check=True, **extra):
        _need_tx(self.doc, "New" + kind)
        if check:
            for arr in loops:
                _on_plane([p for c in arr for p in c.pts], sp.GetPlane(), "New" + kind)
        f = GenericForm(self.doc, kind, solid, sp, loops, **extra)
        self.doc.add(f)
        self.doc.log.append((kind, solid))
        return f

    def NewExtrusion(self, solid, arr, sp, end):
        f = self._form("Extrusion", solid, sp, arr, end=end)
        f.params["EXTRUSION_START_PARAM"] = Parameter(0.0)
        f.params["EXTRUSION_END_PARAM"] = Parameter(end)
        return f

    def NewRevolution(self, solid, arr, sp, axis, a0, a1):
        return self._form("Revolution", solid, sp, arr, axis=axis, angles=(a0, a1))

    def NewSweep(self, solid, path, sp, prof, i, loc):
        _on_plane([p for c in path for p in c.pts], sp.GetPlane(), "NewSweep (path)")
        return self._form("Sweep", solid, sp, prof[1], check=False, path=path, location=loc)

    def NewBlend(self, solid, top, base, sp):
        f = self._form("Blend", solid, sp, [base], top=top)
        f.params["BLEND_END_PARAM"] = Parameter(None)
        return f


class _AppCreate(object):
    def NewCurveLoopsProfile(self, arr): return ("profile", arr)


class FamilyParameter(object):
    def __init__(self, name, spec="material"):
        self.name = name
        self.Definition = types.SimpleNamespace(Name=name, GetDataType=lambda: spec)


class _FamilyManager(object):
    def __init__(self, doc): self.doc, self.params, self.links = doc, {}, []
    def get_Parameter(self, name): return self.params.get(name)
    def AssociateElementParameterToFamilyParameter(self, p, fp): self.links.append((p, fp.name))


class Category(object):
    def __init__(self, name, subs=()):
        self.Name, self.Id = name, ElementId()
        self.SubCategories = [Category(s) for s in subs]


class FailureHandlingOptions(object):
    def __init__(self): self.pre, self.modal, self.clear = None, True, False
    def SetFailuresPreprocessor(self, p): self.pre = p
    def SetForcedModalHandling(self, b): self.modal = b
    def SetClearAfterRollback(self, b): self.clear = b


class _Failure(object):
    def __init__(self, severity, text): self.severity, self.text = severity, text
    def GetSeverity(self): return self.severity
    def GetDescriptionText(self): return self.text


class _FailuresAccessor(object):
    def __init__(self, failures): self.failures, self.deleted = list(failures), []
    def GetFailureMessages(self): return list(self.failures)

    def DeleteWarning(self, m):
        self.failures.remove(m)
        self.deleted.append(m.text)


class Transaction(object):
    def __init__(self, doc, name):
        self.doc, self.name, self.state, self.opts, self.disposed = doc, name, None, FailureHandlingOptions(), False
        doc.log.append(("Transaction", name))
        doc.transactions.append(self)

    def GetFailureHandlingOptions(self): return self.opts
    def SetFailureHandlingOptions(self, o): self.opts = o

    def Start(self):
        self.state = "started"; self.doc.IsModifiable = True
        return TransactionStatus.Started

    def Commit(self):
        self.doc.IsModifiable = False
        fails = [_Failure(s, t) for s, t in self.doc.pending_failures]
        if fails:
            acc = _FailuresAccessor(fails)
            if self.opts.pre is None and self.opts.modal:
                raise RuntimeError("modal dialog box: the user would be blocked")
            res = self.opts.pre.PreprocessFailures(acc)
            self.doc.deleted_warnings = acc.deleted
            if res == FailureProcessingResult.ProceedWithRollBack:
                self.state = "rolled back"
                return TransactionStatus.RolledBack
        self.state = "ended"
        return TransactionStatus.Committed

    def RollBack(self):
        self.state = "rolled back"; self.doc.IsModifiable = False

    def HasStarted(self): return self.state is not None
    def HasEnded(self): return self.state in ("ended", "rolled back")
    def Dispose(self): self.disposed = True


class _Box(object):
    """Out parameter, IronPython style (StrongBox)."""

    def __init__(self, v=None): self.Value = v


class Family(Element):
    def __init__(self, doc, name):
        Element.__init__(self, doc)
        self.Name = name


class FamilyDocument(object):
    def __init__(self, planes=(), subcategories=(), title="Family1"):
        self.elements, self.log, self.IsModifiable = {}, [], False
        self.transactions, self.pending_failures, self.deleted_warnings = [], [], []
        self.Title = title
        self.FamilyCreate, self.FamilyManager = _FamilyCreate(self), _FamilyManager(self)
        self.Application = types.SimpleNamespace(Create=_AppCreate())
        self.OwnerFamily = types.SimpleNamespace(FamilyCategory=Category("Generic Models", subcategories))
        self.elements_add(Level(self, "Ref. Level"))
        for name, normal, origin, role in planes:
            self.elements_add(ReferencePlane(self, name, normal, origin, role))

    def elements_add(self, el):
        self.elements[el.Id.Value] = el
        return el

    add = elements_add

    def GetElement(self, eid): return self.elements[eid.Value]

    def Regenerate(self):
        _need_tx(self, "Regenerate")
        self.log.append(("Regenerate",))

    def CombineElements(self, arr):
        _need_tx(self, "CombineElements")
        self.log.append(("Combine", [e.Id.Value for e in arr]))
        return arr

    def LoadFamily(self, project, opts):
        """Simulates a reload: calls the callback the IronPython way (box), then the pythonnet way (tuple)."""
        box = _Box()
        r1 = opts.OnFamilyFound(True, box)
        r2 = opts.OnFamilyFound(True, False)
        src, box2 = _Box(), _Box()
        r3 = opts.OnSharedFamilyFound(None, True, src, box2)
        r4 = opts.OnSharedFamilyFound(None, True, FamilySource.Project, False)
        self.log.append(("LoadFamily", r1, box.Value, r2, r3, src.Value, box2.Value, r4))
        return Family(project, self.Title)


class ElementTransformUtils(object):
    @staticmethod
    def MirrorElements(doc, ids, plane, copy):
        _need_tx(doc, "MirrorElements")
        out = []
        for i in ids:
            el = Element(doc)
            doc.add(el)
            out.append(el.Id)
        doc.log.append(("Mirror", len(out), copy))
        return out


class FilteredElementCollector(object):
    def __init__(self, doc): self.doc = doc

    def OfClass(self, cls):
        return [e for e in self.doc.elements.values() if isinstance(e, cls)]


class _List(object):
    """System.Collections.Generic.List[T](iterable)."""

    def __getitem__(self, t): return lambda it=(): list(it)



class _ImageEnum(object):
    def __getattr__(self, k): return k


ExportRange = ImageFileType = ImageResolution = ZoomFitType = _ImageEnum()


class ImageExportOptions(object):
    def __init__(self): self.views = None

    def SetViewsAndSheets(self, ids):
        if not isinstance(ids, list):
            raise TypeError("SetViewsAndSheets expects a typed .NET list")
        self.views = ids


def _export_image(self, opts):
    """Like Revit: writes <FilePath> - <view name>.png."""
    path = opts.FilePath + " - 3D View - {3D}.png"
    io.open(path, "wb").write(b"png")
    self.log.append(("ExportImage", path))


class _Now(object):
    """DateTime.UtcNow.AddSeconds(s).Ticks, on the same clock as the fake File.GetLastWriteTimeUtc."""

    def AddSeconds(self, s): return types.SimpleNamespace(Ticks=int((time.time() + s) * 1e7))


def install():
    """Installs the fake Autodesk.Revit.DB and System modules (do it before running the pasted blocks)."""
    db = types.ModuleType("Autodesk.Revit.DB")
    for k, v in globals().items():
        if not k.startswith("_") and k not in ("install", "math", "sys", "types", "FT", "io", "os", "time", "fnmatch"):
            setattr(db, k, v)
    db.__all__ = [k for k in dir(db) if not k.startswith("_")]
    root, revit = types.ModuleType("Autodesk"), types.ModuleType("Autodesk.Revit")
    root.Revit, revit.DB = revit, db
    system = types.ModuleType("System")
    system.Guid = types.SimpleNamespace(NewGuid=lambda: "0f0f0f0f-1111-2222-3333-444455556666")
    system.DateTime = types.SimpleNamespace(UtcNow=_Now())
    sio = types.ModuleType("System.IO")
    sio.Path = types.SimpleNamespace(IsPathRooted=os.path.isabs, GetDirectoryName=os.path.dirname,
                                     GetFileName=os.path.basename)
    sio.Directory = types.SimpleNamespace(
        CreateDirectory=lambda d: os.makedirs(d, exist_ok=True),
        GetFiles=lambda d, pat, *a: [os.path.join(d, f) for f in os.listdir(d) if fnmatch.fnmatch(f, pat)])
    sio.File = types.SimpleNamespace(GetLastWriteTimeUtc=lambda f: types.SimpleNamespace(
        Ticks=int(os.path.getmtime(f) * 1e7)))
    sio.SearchOption = types.SimpleNamespace(AllDirectories="all")
    system.IO = sio
    sys.modules["System.IO"] = sio
    gen = types.ModuleType("System.Collections.Generic")
    gen.List = _List()
    coll = types.ModuleType("System.Collections")
    coll.Generic, system.Collections = gen, coll
    sys.modules.update({"Autodesk": root, "Autodesk.Revit": revit, "Autodesk.Revit.DB": db, "System": system,
                        "System.Collections": coll, "System.Collections.Generic": gen})
    return db

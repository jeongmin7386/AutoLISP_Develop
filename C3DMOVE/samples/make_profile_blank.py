"""Create an isolated AutoCAD 2018-format mm drawing for C3DPROFILEBUILD."""
from pathlib import Path
import ezdxf
from ezdxf import units


def check(path):
    doc = ezdxf.readfile(path)
    assert doc.dxfversion == 'AC1032'
    assert doc.header['$INSUNITS'] == units.MM and doc.header['$TILEMODE'] == 1
    assert doc.header['$MEASUREMENT'] == 1 and doc.header['$CLAYER'] == '0'
    if '$CTAB' in doc.header:
        assert doc.header['$CTAB'].upper() == 'MODEL'
    assert not list(doc.modelspace()) and all(len(b) == 0 for b in doc.blocks)
    assert not any(b.name.upper().startswith('C3DEX18_') for b in doc.blocks)
    assert not any(layer.dxf.name.upper().startswith('C3D_') for layer in doc.layers)
    audit = doc.audit()
    assert not audit.has_errors and not audit.has_fixes
    print(path.name, 'INSUNITS=4 TILEMODE=1, empty MODEL and definitions, audit OK')


def make(path):
    doc = ezdxf.new('R2018', units=units.MM)
    doc.header['$TILEMODE'] = 1
    doc.header['$MEASUREMENT'] = 1
    doc.set_modelspace_vport(height=58, center=(0,5))
    doc.saveas(path)
    check(path)


if __name__ == '__main__':
    make(Path(__file__).with_name('C3DEX18_BLANK.dxf'))

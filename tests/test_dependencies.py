"""Security compatibility floors, independently checked against package advisories."""
from importlib.metadata import version

import pytest
from packaging.version import Version


@pytest.mark.parametrize(('package', 'minimum'), [('Pillow', '13.0.0'), ('streamlit', '1.67.0')])
def test_image_dependency_security_and_compatible_streamlit_floor(package, minimum):
    # Pillow <=12.3.0 is affected by the advisories recorded in AUDIT_REPORT.md.
    # Streamlit 1.65 caps Pillow below13; 1.67 permits the patched major version.
    assert Version(version(package)) >= Version(minimum)

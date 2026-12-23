"""Exercises the public `packaging` library (parsing, comparing, evaluating)."""


def main():
    from packaging.markers import Marker
    from packaging.requirements import Requirement
    from packaging.specifiers import SpecifierSet
    from packaging.utils import canonicalize_name, canonicalize_version, parse_sdist_filename, parse_wheel_filename
    from packaging.version import Version, parse

    assert parse("1.2rc1") < Version("1.2") < Version("1!1.0")
    str(Version("1.2.3+local.1")), Version("1.0.post1").is_postrelease, Version("1.0.dev3").base_version
    wanted = SpecifierSet(">=1.2,<2,!=1.5") & SpecifierSet("~=1.3")
    assert "1.4" in wanted and list(wanted.filter(["1.1", "1.4", "1.5", "2.0"])) == ["1.4"]
    str(wanted), hash(wanted), "1.2.0" in SpecifierSet("==1.2.*")
    requirement = Requirement('demo[extra]>=1.0; python_version >= "3.8" and os_name != "none"')
    str(requirement), requirement.marker.evaluate(), requirement == Requirement(str(requirement))
    assert Marker("extra == 'x' or python_version < '3'").evaluate({"extra": "x"})
    canonicalize_name("My.Demo_Pkg"), canonicalize_version("1.4.0")
    parse_wheel_filename("demo-1.0-py3-none-any.whl"), parse_sdist_filename("demo-1.0.tar.gz")

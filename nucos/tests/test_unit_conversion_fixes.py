"""Targeted regression tests for unit conversion, validation, and data utilities."""

import json
import math
import warnings

import pytest

from nucos import unit_conversion, unit_data


def test_convert_keyword_and_positional_unit_type():
    expected = unit_conversion.convert("volume", "oz", "cc", 25)
    assert math.isclose(expected, 739.33825, rel_tol=1e-5)

    assert math.isclose(
        unit_conversion.convert(unit1="oz", unit2="cc", value=25, unit_type="volume"),
        expected,
        rel_tol=1e-5,
    )
    assert math.isclose(
        unit_conversion.convert(unit_type="volume", unit1="oz", unit2="cc", value=25),
        expected,
        rel_tol=1e-5,
    )
    assert math.isclose(
        unit_conversion.convert("oz", "cc", 25, unit_type="volume"),
        expected,
        rel_tol=1e-5,
    )
    assert math.isclose(
        unit_conversion.convert("oz", "cc", 25, "volume"),
        expected,
        rel_tol=1e-5,
    )
    assert unit_conversion.convert("volume", "oz", "cc", 0) == 0.0
    with pytest.raises(unit_conversion.InvalidUnitTypeError):
        unit_conversion.convert("feet", "miles", 0, unit_type="BadType")


@pytest.mark.parametrize(
    "unit1, unit2, value, expected",
    [
        ("mg/kg", "ppm", 1.0, 1.0),
        ("ppm", "mg/kg", 1.0, 1.0),
        ("ml/l", "ppm", 1.0, 1000.0),
        ("ppm", "ml/l", 1.0, 0.001),
        ("l/m^3", "%", 1.0, 0.1),
        ("%", "l/m^3", 1.0, 10.0),
        ("percent", "mg/kg", 1.0, 10000.0),
        ("mg/kg", "percent", 1.0, 1e-4),
        ("fraction", "mg/kg", 1.0, 1e6),
        ("mg/kg", "fraction", 1.0, 1e-6),
        ("g/kg", "percent", 1.0, 0.1),
        ("percent", "g/kg", 1.0, 10.0),
        ("ppb", "ug/g", 1.0, 1e-3),
        ("ug/g", "ppb", 1.0, 1000.0),
        ("part per trillion", "ng/g", 1.0, 1e-3),
        ("ng/g", "part per trillion", 1.0, 1000.0),
        ("mass per mass", "mg/kg", 1.0, 1e6),
    ],
)
def test_symmetric_concentration_fraction_conversions(unit1, unit2, value, expected):
    assert math.isclose(
        unit_conversion.convert(unit1, unit2, value),
        expected,
        rel_tol=1e-9,
    )


@pytest.mark.parametrize(
    "unit1, unit2",
    [
        ("ml/l", "mg/kg"),
        ("mg/kg", "ml/l"),
        ("g/kg", "ml/l"),
        ("ml/l", "g/kg"),
        ("oz", "cc"),
        ("oz", "ml"),
        ("micron", "g/m^2"),
        ("mass per mass", "ml/l"),
        ("ml/l", "mass per mass"),
        ("ppm", "bogus"),
    ],
)
def test_incompatible_three_arg_conversions_rejected(unit1, unit2):
    with pytest.raises(unit_conversion.InvalidUnitError):
        unit_conversion.convert(unit1, unit2, 1.0)


def test_explicit_concentration_unit_type_still_rejects_mass_fraction_unit():
    with pytest.raises(unit_conversion.InvalidUnitError):
        unit_conversion.convert("concentration", "ppm", "mg/kg", 1.0)


@pytest.mark.parametrize(
    "units_dict",
    [
        {"unit_1": (1.0, ["Name1"]), "unit_2": (2.0, ["name1"])},
        {"unit_1": (1.0, ["Foo Bar"]), "unit_2": (2.0, ["foobar"])},
        {"unit_1": (1.0, ["a.b"]), "unit_2": (2.0, ["AB"])},
        {"Unit 1": (1.0, ["unit1"])},
    ],
)
def test_converter_class_dupcheck_uses_simplified_synonym(units_dict):
    with pytest.raises(ValueError, match="Duplicate synonym"):
        unit_conversion.ConverterClass("Test Type", units_dict)


def test_write_all_unit_names_stdout(capsys):
    unit_data.write_all_unit_names(format="txt", filename=None)
    captured = capsys.readouterr()
    assert "NUCOS Unit List" in captured.out
    assert "Kinematic Viscosity:" in captured.out


def test_dump_to_json_closes_file_and_supports_stdout(tmp_path, capsys):
    out_file = tmp_path / "units.json"
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ResourceWarning)
        unit_data.dump_to_json(str(out_file))
    assert not [w for w in caught if issubclass(w.category, ResourceWarning)]
    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert "Length" in loaded

    unit_data.dump_to_json(filename=None)
    captured = capsys.readouterr()
    stdout_loaded = json.loads(captured.out)
    assert "Length" in stdout_loaded


def test_get_unit_abbreviation_no_synonyms():
    with pytest.warns(DeprecationWarning):
        assert unit_conversion.GetUnitAbbreviation("Pressure", "bar") == "bar"


def test_get_primary_name_errors():
    with pytest.raises(unit_conversion.NotSupportedUnitError):
        unit_conversion.get_primary_name("bogus")
    with pytest.raises(unit_conversion.NotSupportedUnitError):
        unit_conversion.get_primary_name("kgss")
    with pytest.raises(unit_conversion.InvalidUnitTypeError):
        unit_conversion.get_primary_name("kg", unit_type="bogus")
    with pytest.raises(unit_conversion.InvalidUnitError):
        unit_conversion.get_primary_name("bogus", unit_type="length")


def test_density_api_and_oil_volume_zero_division_guards():
    with pytest.raises(ValueError, match="-131.5"):
        unit_conversion.convert("density", "API", "SG", -131.5)
    with pytest.raises(ValueError, match="zero density"):
        unit_conversion.convert("density", "SG", "API", 0)
    with pytest.raises(ValueError, match="zero density"):
        unit_conversion.convert("density", "kg/m^3", "API", 0)
    with pytest.raises(ValueError, match="zero"):
        unit_conversion.OilQuantityConverter.ToVolume(1, "kg", 0, "kg/m^3", "l")
    with pytest.raises(ValueError, match="-131.5"):
        unit_conversion.OilQuantityConverter.ToVolume(1, "kg", -131.5, "API", "l")
    with pytest.raises(ValueError, match="-131.5"):
        unit_conversion.OilQuantityConverter.ToMass(1, "l", -131.5, "API", "kg")


def test_volume_fraction_excludes_mass_per_mass_synonym():
    syns = unit_data.ConvertDataUnits["Volume Fraction"]["fraction (decimal)"][1]
    assert "mass per mass" not in syns
    with pytest.raises(unit_conversion.InvalidUnitError):
        unit_conversion.convert("volume fraction", "mass per mass", "ml/l", 1.0)

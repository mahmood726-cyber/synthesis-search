"""A heading containing "and" or "or" is still refused, and the message says how to fix it."""
import pytest

from allsearch import ovid, pubmed


def error(line):
    return ovid.parse([line])[0].error


@pytest.mark.parametrize("line, repair", [
    ("Wounds and Injuries/", '"Wounds and Injuries"/'),
    ("exp Wounds and Injuries/", 'exp "Wounds and Injuries"/'),
    ("*Nausea and Vomiting/", '*"Nausea and Vomiting"/'),
    ("exp *Bites and Stings/", 'exp *"Bites and Stings"/'),
    ("Neoplasms, Germ Cell and Embryonal/dt, th",
     '"Neoplasms, Germ Cell and Embryonal"/dt, th'),
])
def test_the_refusal_gives_the_quoted_form(line, repair):
    message = error(line)
    assert "quotation marks" in message and "one heading" in message
    assert message.endswith(repair)


@pytest.mark.parametrize("line", [
    "Wounds and Injuries/", "exp Wounds and Injuries/", "*Nausea and Vomiting/",
    "exp *Bites and Stings/",
])
def test_the_suggested_line_translates_as_one_heading(line):
    repair = error(line).split("write: ")[1]
    query = pubmed.translate([repair])[0]
    name = line.removeprefix("exp ").lstrip("*").rstrip("/")
    assert f'"{name}"[' in query


@pytest.mark.parametrize("line", [
    "asthma or exp Lung Diseases/",      # two things on one line, not one name
    "exp Heart Failure and asthma.ti.",  # no closing slash
    "exp Neoplasms",
    "(Wounds and Injuries)/",
    "Wounds and Injuries.ti./",
    "Lung/ and Wounds or Injuries/",
])
def test_other_refusals_get_no_such_advice(line):
    message = error(line)
    assert message and "write: " not in message


def test_a_line_number_joined_to_a_heading_still_translates():
    query = pubmed.translate(["asthma.ti.", "1 or Lung/"])[0]
    assert "asthma[ti]" in query and '"Lung"[mh:noexp]' in query


@pytest.mark.parametrize("lines", [
    ["asthma.ti.", "1 and Wounds and Injuries/"],
    ["asthma.ti.", "Wounds and 1/"],
])
def test_no_advice_when_a_part_is_a_line_number(lines):
    message = ovid.parse(lines)[-1].error
    assert "write: " not in message

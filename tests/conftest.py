import pytest

from workforce_ai.opportunity import assess_all
from workforce_ai.pipeline import run
from workforce_ai.skills import analyse
from workforce_ai.synthetic import generate_workforce


@pytest.fixture(scope="session")
def workforce():
    return generate_workforce(n=300, seed=3)


@pytest.fixture(scope="session")
def assessments():
    return assess_all()


@pytest.fixture(scope="session")
def analysis(workforce, assessments):
    return analyse(workforce, assessments)


@pytest.fixture(scope="session")
def pipeline_result():
    return run(n=250, seed=5, mc_runs=40)

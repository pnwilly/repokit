import shutil
import subprocess

import pytest

from repokit.leaks import DEFAULT_CONFIG

pytestmark = pytest.mark.skipif(not shutil.which("gitleaks"), reason="gitleaks is not installed")


def findings(text: str) -> bool:
	result = subprocess.run(
		["gitleaks", "stdin", "--config", str(DEFAULT_CONFIG), "--no-banner", "--redact"],
		input=text,
		capture_output=True,
		text=True,
	)
	return result.returncode != 0


@pytest.mark.parametrize(
	"text",
	[
		"pin = 'P051234567Q'",
		"phone = '+254 722 123 456'",
		"phone = '0722123456'",
		"iban = 'DE44500105175407324931'",
	],
)
def test_real_looking_data_is_found(text):
	assert findings(text)


@pytest.mark.parametrize(
	"text",
	[
		"pin = 'A000000000X'",
		"phone = '0700 000 123'",
		"phone = '+254700000123'",
		"iban = 'DE89 3704 0044 0532 0130 00'",
		"invoice = 'INV-2402705'",
	],
)
def test_invented_examples_and_ordinary_ids_pass(text):
	assert not findings(text)

from collections.abc import Callable
from typing import get_args

import pytest

from hijridate import locales


@pytest.fixture(scope="class")
def _all_locales(request):
    request.cls.locales = locales._locale_map


@pytest.mark.usefixtures("_all_locales")
class TestLocalesValidity:
    locales = None

    def test_locale_data_structure(self):
        assert tuple(self.locales.keys())[:-1] == get_args(locales.Language)
        for locale_cls in self.locales.values():
            assert len(locale_cls.language_tag) == 2
            assert locale_cls.language_tag.islower()
            assert len(locale_cls.month_names) == 12
            assert all(locale_cls.month_names)  # not blank or None
            assert len(locale_cls.gregorian_month_names) == 12
            assert all(locale_cls.gregorian_month_names)  # not blank or None
            assert len(locale_cls.day_names) == 7
            assert all(locale_cls.day_names)  # not blank or None
            assert locale_cls.notation is not None
            assert locale_cls.gregorian_notation is not None

    def test_locale_map(self):
        assert len(locales._locale_map) > 0
        assert "en" in locales._locale_map

    def test_duplicated_language_tag(self):
        with pytest.raises(LookupError):

            class ExtraLocale(locales.Locale):
                language_tag = "en"


class TestGettingLocale:
    class CustomLocale(locales.EnglishLocale):
        language_tag = "xx"

    @pytest.mark.parametrize(
        "tag",
        [
            "xx",
            "XX",
            "xx-YY",
            "xx-yy",
            "xx_yy",
            "xx_YY",
            "xx_YY.UTF-8",
        ],
    )
    def test_locale_possible_names(self, tag):
        assert locales.get_locale(tag).__class__ == self.CustomLocale

    def test_unsupported_language(self):
        with pytest.raises(ValueError, match="unsupported language: xy"):
            locales.get_locale("xy")


@pytest.mark.parametrize(
    ("get_name", "names"),
    [
        (locales.EnglishLocale().month_name, locales.EnglishLocale.month_names),
        (
            locales.EnglishLocale().gregorian_month_name,
            locales.EnglishLocale.gregorian_month_names,
        ),
        (locales.EnglishLocale().day_name, locales.EnglishLocale.day_names),
    ],
)
def test_locale_names_use_one_based_indexes(
    get_name: Callable[[int], str], names: tuple[str, ...]
) -> None:
    assert get_name(1) == names[0]
    assert get_name(len(names)) == names[-1]
    for index in (0, -1, len(names) + 1):
        with pytest.raises(IndexError):
            get_name(index)

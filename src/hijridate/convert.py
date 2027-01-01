"""Main module of the HijriDate package."""

import datetime
import re

from bisect import bisect
from operator import index
from typing import Self

from hijridate import helpers, locales, ummalqura

_ISO_FORMAT = re.compile(r"\d{4}-\d{2}-\d{2}")
_MIN_YEAR, _MAX_YEAR = (date[0] for date in ummalqura.HIJRI_RANGE)
_MAX_MONTH = 12
_MONTH_COUNT = len(ummalqura.MONTH_STARTS) - 1
_FIRST_DAY, _END_DAY = ummalqura.MONTH_STARTS[0], ummalqura.MONTH_STARTS[-1]


class Hijri:
    """A Hijri object represents a date in lunar Hijri calendar.

    Args:
        year: Hijri year.
        month: Hijri month.
        day: Hijri day.
        validate: Whether to validate Hijri input or not. Without
            validation, a day or month beyond its limit rolls over into
            the following month or year when the date is converted.

    Raises:
        TypeError: When a date component is not an integer.
        OverflowError: When ``year`` is out of supported Hijri range.
        ValueError: When ``month`` is not within the range of `1-12`.
        ValueError: When ``day`` is not within the range of
            `1-month_length` for month.
    """

    __slots__ = "_day", "_month", "_year"

    def __init__(self, year: int, month: int, day: int, *, validate: bool = True):
        if validate:
            year = index(year)
            month = index(month)
            day = index(day)
            if not _MIN_YEAR <= year <= _MAX_YEAR:
                message = f"year must be in {_MIN_YEAR}-{_MAX_YEAR}, got '{year}'"
                raise OverflowError(message)
            if not 1 <= month <= _MAX_MONTH:
                message = f"month must be in 1-{_MAX_MONTH}, got '{month}'"
                raise ValueError(message)
            month_starts = ummalqura.MONTH_STARTS
            position = (year - 1) * 12 + month - 1 - ummalqura.HIJRI_OFFSET
            month_length = month_starts[position + 1] - month_starts[position]
            if not 1 <= day <= month_length:
                message = f"day must be in 1-{month_length} for month, got '{day}'"
                raise ValueError(message)
        self._year = year
        self._month = month
        self._day = day

    def __repr__(self) -> str:
        class_name = self.__class__.__name__
        return f"{class_name}({self._year}, {self._month}, {self._day})"

    def __str__(self) -> str:
        return self.isoformat()

    def __hash__(self) -> int:
        return hash(("Hijri", self._year, self._month, self._day))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Hijri):
            return NotImplemented
        return self._compare(other) == 0

    def __gt__(self, other: object) -> bool:
        if not isinstance(other, Hijri):
            return NotImplemented
        return self._compare(other) > 0

    def __ge__(self, other: object) -> bool:
        if not isinstance(other, Hijri):
            return NotImplemented
        return self._compare(other) >= 0

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Hijri):
            return NotImplemented
        return self._compare(other) < 0

    def __le__(self, other: object) -> bool:
        if not isinstance(other, Hijri):
            return NotImplemented
        return self._compare(other) <= 0

    def _compare(self, other: "Hijri") -> int:
        self_date = self.datetuple()
        other_date = other.datetuple()
        return 0 if self_date == other_date else 1 if self_date > other_date else -1

    @classmethod
    def fromisoformat(cls, date_string: str) -> Self:
        """Construct Hijri object from an ISO formatted Hijri date.

        Args:
            date_string: Hijri date in ISO format ``YYYY-MM-DD``.
        """
        if not _ISO_FORMAT.fullmatch(date_string):
            message = f"Invalid isoformat string: {date_string!r}"
            raise ValueError(message)
        year, month, day = map(int, date_string.split("-"))
        return cls(year, month, day)

    @classmethod
    def today(cls) -> Self:
        """Construct Hijri object from today's date."""
        return cls(*Gregorian.today().to_hijri().datetuple(), validate=False)

    @property
    def year(self) -> int:
        """Return year as an integer."""
        return self._year

    @property
    def month(self) -> int:
        """Return month as an integer."""
        return self._month

    @property
    def day(self) -> int:
        """Return day as an integer."""
        return self._day

    def datetuple(self) -> tuple[int, int, int]:
        """Return date as a tuple of (year, month, day)."""
        return self._year, self._month, self._day

    def isoformat(self) -> str:
        """Return date in ISO format i.e. ``YYYY-MM-DD``."""
        return f"{self._year:04}-{self._month:02}-{self._day:02}"

    def dmyformat(self, separator: str = "/", *, padding: bool = True) -> str:
        """Return date in day-month-year format (``DD/MM/YYYY`` by default).

        Args:
            separator: String that separates the day, month, and year values.
            padding: Whether to add a leading zero as a padding character to
                fill day and month values when less than 10.
        """
        day = f"{self._day:02}" if padding else self._day
        month = f"{self._month:02}" if padding else self._month
        return f"{day}{separator}{month}{separator}{self._year}"

    def year_length(self) -> int:
        """Return number of days in year.

        Raises:
            OverflowError: When the year of an unvalidated date is out of
                supported Hijri range.
        """
        month_starts = ummalqura.MONTH_STARTS
        first_index, last_index = self._year_indexes()
        return month_starts[last_index + 1] - month_starts[first_index]

    def month_length(self) -> int:
        """Return number of days in month.

        Raises:
            OverflowError: When the month of an unvalidated date is out of
                supported Hijri range.
        """
        month_starts = ummalqura.MONTH_STARTS
        index = self._month_index()
        return month_starts[index + 1] - month_starts[index]

    def month_name(self, language: locales.Language = "en") -> str:
        """Return month name.

        Args:
            language: Two-letter language code for localized month name.
        """
        return locales.get_locale(language).month_name(self._month)

    def weekday(self) -> int:
        """Return day of week, where Monday is 0 and Sunday is 6."""
        jdn = self.to_julian()
        return int(jdn % 7)

    def isoweekday(self) -> int:
        """Return day of week, where Monday is 1 and Sunday is 7."""
        jdn = self.to_julian()
        return int(jdn % 7) + 1

    def day_name(self, language: locales.Language = "en") -> str:
        """Return day name.

        Args:
            language: Two-letter language code for localized day name.
        """
        return locales.get_locale(language).day_name(self.isoweekday())

    @staticmethod
    def notation(language: locales.Language = "en") -> str:
        """Return calendar era notation.

        Args:
            language: Two-letter language code for localized era notation.
        """
        return locales.get_locale(language).notation

    def to_julian(self) -> int:
        """Return corresponding Julian day number (JDN).

        Raises:
            OverflowError: When an unvalidated date is out of supported
                Hijri range.
        """
        month_starts = ummalqura.MONTH_STARTS
        index = self._month_index()
        rjd = month_starts[index] + self._day - 1
        if not _FIRST_DAY <= rjd < _END_DAY:
            raise self._range_error()
        return helpers.rjd_to_jdn(rjd)

    def to_gregorian(self) -> "Gregorian":
        """Return Gregorian object for the corresponding Hijri date.

        Raises:
            OverflowError: When an unvalidated date is out of supported
                Hijri range.
        """
        jdn = self.to_julian()
        ordinal = helpers.jdn_to_ordinal(jdn)
        return Gregorian.fromordinal(ordinal)

    def _year_indexes(self) -> tuple[int, int]:
        """Return year's first and last indexes in ummalqura month starts."""
        first_index = (self._year - 1) * 12 - ummalqura.HIJRI_OFFSET
        last_index = first_index + 11
        if first_index < 0 or last_index >= _MONTH_COUNT:
            raise self._range_error()
        return first_index, last_index

    def _month_index(self) -> int:
        """Return month's index in ummalqura month starts."""
        prior_months = (self._year - 1) * 12 + self._month - 1
        month_index = prior_months - ummalqura.HIJRI_OFFSET
        if not 0 <= month_index < _MONTH_COUNT:
            raise self._range_error()
        return month_index

    def _range_error(self) -> OverflowError:
        """Return the error for a date outside the supported Hijri range."""
        min_date, max_date = ummalqura.HIJRI_RANGE
        min_date_iso = "-".join([f"{i:02}" for i in min_date])
        max_date_iso = "-".join([f"{i:02}" for i in max_date])
        message = (
            f"date must be in '{min_date_iso}'-'{max_date_iso}', "
            f"got '{self.isoformat()}'"
        )
        return OverflowError(message)


class Gregorian(datetime.date):
    """A Gregorian object represents a date in Gregorian calendar.

    Args:
        year (int): Gregorian year.
        month (int): Gregorian month.
        day (int): Gregorian day.
    """

    __slots__ = ()

    @classmethod
    def fromdate(cls, date_object: datetime.date) -> Self:
        """Construct Gregorian object from a Python date object.

        Args:
            date_object: Python date object.
        """
        year, month, day = date_object.timetuple()[:3]
        return cls(year, month, day)

    def datetuple(self) -> tuple[int, int, int]:
        """Return date as a tuple of (year, month, day)."""
        return self.year, self.month, self.day

    def dmyformat(self, separator: str = "/", *, padding: bool = True) -> str:
        """Return date in day-month-year format (``DD/MM/YYYY`` by default).

        Args:
            separator: String that separates the day, month, and year values.
            padding: Whether to add a leading zero as a padding character to
                fill day and month values when less than 10.
        """
        day = f"{self.day:02}" if padding else self.day
        month = f"{self.month:02}" if padding else self.month
        return f"{day}{separator}{month}{separator}{self.year}"

    def month_name(self, language: locales.Language = "en") -> str:
        """Return month name.

        Args:
            language: Two-letter language code for localized month name.
        """
        return locales.get_locale(language).gregorian_month_name(self.month)

    def day_name(self, language: locales.Language = "en") -> str:
        """Return day name.

        Args:
            language: Two-letter language code for localized day name.
        """
        return locales.get_locale(language).day_name(self.isoweekday())

    @staticmethod
    def notation(language: locales.Language = "en") -> str:
        """Return calendar era notation.

        Args:
            language: Two-letter language code for localized era notation.
        """
        return locales.get_locale(language).gregorian_notation

    def to_julian(self) -> int:
        """Return corresponding Julian day number (JDN)."""
        ordinal = self.toordinal()
        return helpers.ordinal_to_jdn(ordinal)

    def to_hijri(self) -> Hijri:
        """Return Hijri object for the corresponding Gregorian date.

        Raises:
            OverflowError: When date is out of supported Gregorian range.
        """
        self._check_range()
        jdn = self.to_julian()
        rjd = helpers.jdn_to_rjd(jdn)
        month_starts = ummalqura.MONTH_STARTS
        index = bisect(month_starts, rjd) - 1
        months = index + ummalqura.HIJRI_OFFSET
        years = int(months / 12)
        year = years + 1
        month = months - (years * 12) + 1
        day = rjd - month_starts[index] + 1
        # The values come from the table, so they need no validation.
        hijri = Hijri.__new__(Hijri)
        hijri._year = year
        hijri._month = month
        hijri._day = day
        return hijri

    def _check_range(self) -> None:
        """Check if Gregorian date is within valid range."""
        min_date, max_date = ummalqura.GREGORIAN_RANGE
        if not min_date <= (self.year, self.month, self.day) <= max_date:
            min_date_iso = "-".join([f"{i:02}" for i in min_date])
            max_date_iso = "-".join([f"{i:02}" for i in max_date])
            message = (
                f"date must be in '{min_date_iso}'-'{max_date_iso}', "
                f"got '{self.isoformat()}'"
            )
            raise OverflowError(message)

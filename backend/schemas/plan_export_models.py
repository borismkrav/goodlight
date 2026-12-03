"""Shared models for exporting a plan as a PDF file.

These are pure Pydantic models with no I/O. `PlanPdfExportOptions` is what the
export dialog sends as query parameters: which tabs of the plan go into the
file and which colors the pages use. The same values are passed on to the
print page that Chromium opens, so the rules live here once and the route
answers 422 for a bad value before a browser is started.
`PlanPdfViewerSettings` carries the language and time zone of the person's
browser, so the dates in the file read the way they read on screen.
"""

import re
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator

PlanExportSection = Literal[
    "shots", "day", "conditions", "kit", "moodboard", "people", "notes"
]
"""A plan tab that can be included in the PDF.

The names match the `PlanTabSectionKey` keys in the frontend's
`planSections.ts`. "conditions" is the Light & Weather tab. Overview is not
listed because it is always printed as the cover page.
"""

PlanExportColorScheme = Literal["light", "dark"]
"""Whether the PDF pages use the light or the dark color tokens."""

PlanExportMoodboardGrouping = Literal["folders", "flat"]
"""How the Moodboard tab's pictures are laid out in the PDF.

The names match `MoodboardGrouping` in the frontend's
`MoodboardGroupingToggle.tsx`: "folders" prints one section per folder, and
"flat" prints every picture one after another with no folder headings.
"""

PlanExportTimelineFormat = Literal["list", "gantt", "both"]
"""How the Timeline tab is drawn in the PDF.

The names match `TimelineFormat` in the frontend's `TimelineFormatToggle.tsx`:
"list" prints the call sheet (every block in time order), "gantt" prints the
chart the Timeline tab shows on screen, and "both" prints the chart followed by
the call sheet.
"""


class PlanPdfExportOptions(BaseModel):
    """The choices a person makes in the export dialog.

    Attributes:
        sections: The tabs to print after the cover page. At least one, so a
            file never holds a cover page alone.
        color_scheme: The light or the dark set of color tokens.
        uses_custom_colors: True to print with the person's own primary,
            secondary, tertiary and neutral colors from the Appearance
            settings page, False for the colors the app ships with.
        moodboard_grouping: Whether the Moodboard tab is printed in folders or
            as one flat run of pictures (the default). It has no effect when
            the moodboard is not one of the `sections`.
        timeline_format: Whether the Timeline tab is printed as a call sheet
            (the default), as the Gantt chart, or as both. It has no effect
            when the timeline is not one of the `sections`.
    """

    sections: Annotated[list[PlanExportSection], Field(min_length=1)]
    color_scheme: PlanExportColorScheme = "light"
    uses_custom_colors: bool = False
    moodboard_grouping: PlanExportMoodboardGrouping = "flat"
    timeline_format: PlanExportTimelineFormat = "list"


LANGUAGE_TAG_PATTERN = re.compile(pattern=r"^[A-Za-z]{2,3}(-[A-Za-z0-9]{1,8})*$")
"""The shape of a browser language tag such as `en`, `ja-JP` or `zh-Hant-TW`."""


class PlanPdfViewerSettings(BaseModel):
    """The language and time zone of the browser that asked for the PDF.

    The server's Chromium has its own language and time zone, so a shoot date
    printed from `new Date()` can be a day behind for a person in Tokyo and is
    written in English for everyone. The app's browser sends both values in the
    `X-Client-Locale` and `X-Client-Timezone` headers, and the export opens
    Chromium with them. A value that Chromium would refuse, such as a made-up
    time zone, is replaced by None so a bad header never fails the export.

    Attributes:
        locale: The browser's language tag, such as `ja-JP`, or None to keep
            Chromium's default.
        time_zone_name: An IANA time zone name, such as `Asia/Tokyo`, or None
            to keep the server's time zone.
    """

    locale: str | None = None
    time_zone_name: str | None = None

    @field_validator("locale", mode="after")
    @classmethod
    def drop_locale_that_is_not_a_language_tag(cls, locale: str | None) -> str | None:
        """Return None for text that is not shaped like a language tag.

        Args:
            locale: The `X-Client-Locale` header value, or None.

        Returns:
            The same text when it looks like `en` or `ja-JP`, otherwise None.
        """
        if locale is None or LANGUAGE_TAG_PATTERN.match(string=locale) is None:
            return None
        return locale

    @field_validator("time_zone_name", mode="after")
    @classmethod
    def drop_time_zone_name_that_is_unknown(
        cls, time_zone_name: str | None
    ) -> str | None:
        """Return None for a time zone name this server does not know.

        Args:
            time_zone_name: The `X-Client-Timezone` header value, or None.

        Returns:
            The same name when `zoneinfo` knows it, otherwise None.
        """
        if time_zone_name is None:
            return None
        try:
            ZoneInfo(key=time_zone_name)
        except (ZoneInfoNotFoundError, ValueError):
            return None
        return time_zone_name

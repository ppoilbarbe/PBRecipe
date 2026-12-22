# SPDX-FileCopyrightText: Philippe Poilbarbe <philippe@cardolan.net>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Data model for the banner/logo shown with the site presentation text."""

from __future__ import annotations

from dataclasses import dataclass, field

from pbrecipe.constants import DEFAULT_BANNER_POSITION


@dataclass
class SiteBanner:
    position: str = DEFAULT_BANNER_POSITION  # one of BANNER_POSITIONS
    width: int = 0  # displayed size, % of the image's own width, 0 = auto
    height: int = 0  # same, % of the image's own height
    mime_type: str = "image/jpeg"
    data: bytes | None = field(default=None, repr=False)

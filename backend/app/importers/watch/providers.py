from __future__ import annotations

import asyncio
from dataclasses import dataclass
import html as html_lib
import json
import re
from typing import Protocol
from urllib.request import Request, urlopen
from xml.etree import ElementTree


@dataclass(frozen=True)
class WatchCatalogCapabilities:
    discover_collections: bool = False
    discover_models: bool = False
    discover_references: bool = False
    fetch_specifications: bool = False
    fetch_media_candidates: bool = False
    rate_limit_per_minute: int = 0
    request_delay_seconds: float = 0.0


class WatchCatalogProvider(Protocol):
    name: str
    capabilities: WatchCatalogCapabilities

    async def discover_collections(self, checkpoint: dict) -> tuple[list[dict], dict]: ...
    async def discover_models(self, collection: dict, checkpoint: dict) -> tuple[list[dict], dict]: ...
    async def discover_references(self, model: dict, checkpoint: dict) -> tuple[list[dict], dict]: ...
    async def fetch_specifications(self, reference: dict) -> dict | None: ...
    async def fetch_media_candidates(self, reference: dict) -> list[dict]: ...


class GenericReviewOnlyProvider:
    """Safe fallback for scope-only brands.

    It deliberately does no discovery and never fabricates a model. Admin,
    CSV, official-source, licensed-feed, or seller imports may later provide
    reviewed rows through the existing staging pipeline.
    """

    name = "GenericReviewOnlyProvider"
    capabilities = WatchCatalogCapabilities()

    async def discover_collections(self, checkpoint: dict) -> tuple[list[dict], dict]:
        return [], checkpoint

    async def discover_models(self, collection: dict, checkpoint: dict) -> tuple[list[dict], dict]:
        return [], checkpoint

    async def discover_references(self, model: dict, checkpoint: dict) -> tuple[list[dict], dict]:
        return [], checkpoint

    async def fetch_specifications(self, reference: dict) -> dict | None:
        return None

    async def fetch_media_candidates(self, reference: dict) -> list[dict]:
        return []


class TissotOfficialCatalogProvider:
    """Read the official Tissot US product sitemap and product pages.

    Discovered rows remain review-required. The provider extracts only
    explicitly labelled values from the manufacturer page and never guesses a
    missing specification.
    """

    name = "TissotOfficialCatalogProvider"
    brand_name = "Tissot"
    product_sitemap = (
        "https://www.tissotwatches.com/en-us/"
        "sitemap-custom-sitemap_0-product-en_US.xml"
    )
    user_agent = "WatchBuilderCatalog/1.0 (+official catalog import)"
    capabilities = WatchCatalogCapabilities(
        discover_collections=True,
        discover_models=True,
        discover_references=True,
        fetch_specifications=True,
        rate_limit_per_minute=30,
        request_delay_seconds=2.0,
    )

    @classmethod
    def _get(cls, url: str) -> bytes:
        request = Request(url, headers={"User-Agent": cls.user_agent})
        with urlopen(request, timeout=35) as response:
            return response.read()

    async def discover_collections(self, checkpoint: dict) -> tuple[list[dict], dict]:
        return [{"name": "Official current catalog", "sitemap_url": self.product_sitemap}], checkpoint

    async def discover_models(self, collection: dict, checkpoint: dict) -> tuple[list[dict], dict]:
        payload = await asyncio.to_thread(self._get, collection["sitemap_url"])
        root = ElementTree.fromstring(payload)
        urls = [
            element.text
            for element in root.iter()
            if element.tag.endswith("loc")
            and element.text
            and re.search(r"/T[0-9A-Z]+\.html$", element.text)
        ]
        offset = max(0, int(checkpoint.get("offset", 0)))
        limit = max(1, int(checkpoint.get("limit", len(urls))))
        selected = urls[offset : offset + limit]
        return (
            [{"official_url": url} for url in selected],
            {**checkpoint, "offset": offset + len(selected), "total": len(urls)},
        )

    @staticmethod
    def _json_ld(html: str) -> dict | None:
        for raw in re.findall(
            r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>',
            html,
            flags=re.IGNORECASE | re.DOTALL,
        ):
            try:
                value = json.loads(raw.strip())
            except json.JSONDecodeError:
                continue
            if isinstance(value, dict) and value.get("@type") == "Product":
                return value
        return None

    @staticmethod
    def _details(html: str) -> dict[str, str]:
        result: dict[str, str] = {}
        labels = re.findall(
            r'class="[^"]*ti-pdp-details-content[^"]*"[^>]*aria-label="([^"]+)"',
            html,
            flags=re.IGNORECASE,
        )
        known = (
            "SKU", "Weight (g)", "Length (mm)", "Width (mm)",
            "Thickness (mm)", "Lug width (mm)", "Water resistance",
            "Case material", "Case options", "Bezel Material", "Crystal",
            "Movement", "Power reserve (hours)", "Functions", "Main Functions",
            "Dial colour", "Strap material", "Strap colour", "Buckle",
            "Bracelet option",
        )
        for encoded in labels:
            label = html_lib.unescape(encoded).strip()
            for key in sorted(known, key=len, reverse=True):
                prefix = f"{key} "
                if label.startswith(prefix):
                    result[key] = label[len(prefix):].strip()
                    break
        return result

    @classmethod
    def _parse_page(cls, url: str) -> dict | None:
        html = cls._get(url).decode("utf-8", "replace")
        product = cls._json_ld(html)
        if not product or str((product.get("brand") or {}).get("name", "")).casefold() != "tissot":
            return None
        compact_reference = str(product.get("mpn") or product.get("sku") or "").strip()
        if not compact_reference or compact_reference not in url:
            return None
        reference_match = re.search(
            r'<p[^>]+class="[^"]*product-reference[^"]*"[^>]*>([^<]+)</p>',
            html,
            flags=re.IGNORECASE,
        )
        reference = html_lib.unescape(reference_match.group(1)).strip() if reference_match else compact_reference
        model_name = str(product.get("name") or "").strip()
        model_name = re.sub(r"^Tissot\s+", "", model_name, flags=re.IGNORECASE).strip()
        details = cls._details(html)
        if not details.get("Movement"):
            return None
        specifications: dict[str, object] = {}
        numeric_fields = {
            "Length (mm)": "case_length_mm",
            "Width (mm)": "case_diameter_mm",
            "Thickness (mm)": "case_thickness_mm",
            "Lug width (mm)": "lug_width_mm",
            "Weight (g)": "weight_g",
            "Power reserve (hours)": "power_reserve_hours",
        }
        for source_key, target_key in numeric_fields.items():
            if source_key in details:
                try:
                    specifications[target_key] = float(details[source_key])
                except ValueError:
                    pass
        water = details.get("Water resistance", "")
        water_match = re.search(r"\((\d+)\s*m\b", water)
        if water_match:
            specifications["water_resistance_m"] = int(water_match.group(1))
        mapped_strings = {
            "Case material": "case_material",
            "Crystal": "crystal_type",
            "Dial colour": "dial_color",
            "Strap material": "strap_type",
            "Movement": "movement_description",
            "Bezel Material": "bezel_material",
            "Strap colour": "strap_color",
            "Buckle": "buckle_type",
        }
        for source_key, target_key in mapped_strings.items():
            if details.get(source_key):
                specifications[target_key] = details[source_key]
        case_options = details.get("Case options", "")
        if "anti-clockwise rotating bezel" in case_options.casefold():
            specifications["bezel_type"] = "Anti-clockwise rotating bezel"
        if "screw-down crown" in case_options.casefold():
            specifications["crown_type"] = "Screw-down crown"
        functions = [
            details[key]
            for key in ("Functions", "Main Functions", "Case options")
            if details.get(key)
        ]
        if functions:
            specifications["functions_text"] = " · ".join(dict.fromkeys(functions))
        extra = {
            key: value
            for key, value in details.items()
            if key not in numeric_fields and key not in mapped_strings and value
        }
        if extra:
            specifications["extra_specs"] = extra
        return {
            "brand": "Tissot",
            "model_name": model_name or reference,
            "reference_number": reference,
            "aliases": [compact_reference] if compact_reference != reference else [],
            "official_url": url,
            "source_url": url,
            "specifications": specifications,
            "movement_type": details.get("Movement"),
            "data_completeness": "CORE_COMPLETE" if len(specifications) >= 5 else "PARTIAL",
        }

    async def discover_references(self, model: dict, checkpoint: dict) -> tuple[list[dict], dict]:
        record = await asyncio.to_thread(self._parse_page, model["official_url"])
        return ([record] if record else []), checkpoint

    async def fetch_specifications(self, reference: dict) -> dict | None:
        return reference.get("specifications")

    async def fetch_media_candidates(self, reference: dict) -> list[dict]:
        return []


class SeikoOfficialCatalogProvider:
    """Read exact reference pages from Seiko's official US sitemap."""

    name = "SeikoOfficialCatalogProvider"
    brand_name = "Seiko"
    product_sitemap = (
        "https://www.seikowatches.com/vendor/sitemap?xml=us-enSeikoSitemap1.xml"
    )
    user_agent = "WatchBuilderCatalog/1.0 (+official catalog import)"
    capabilities = WatchCatalogCapabilities(
        discover_collections=True,
        discover_models=True,
        discover_references=True,
        fetch_specifications=True,
        rate_limit_per_minute=30,
        request_delay_seconds=2.0,
    )

    @classmethod
    def _get(cls, url: str) -> bytes:
        request = Request(url, headers={"User-Agent": cls.user_agent})
        with urlopen(request, timeout=35) as response:
            return response.read()

    async def discover_collections(self, checkpoint: dict) -> tuple[list[dict], dict]:
        return [{"name": "Official current catalog", "sitemap_url": self.product_sitemap}], checkpoint

    async def discover_models(self, collection: dict, checkpoint: dict) -> tuple[list[dict], dict]:
        payload = await asyncio.to_thread(self._get, collection["sitemap_url"])
        root = ElementTree.fromstring(payload)
        urls: list[str] = []
        seen: set[str] = set()
        for element in root.iter():
            url = element.text
            if not element.tag.endswith("loc") or not url or url in seen:
                continue
            path = [part for part in url.split("?")[0].split("/") if part][2:]
            if (
                len(path) == 4
                and path[0] == "us-en"
                and path[1] == "products"
                and re.fullmatch(r"[a-z0-9-]+", path[2])
                and re.fullmatch(r"[a-z]{2,5}[a-z0-9-]*\d[a-z0-9-]*", path[3], re.IGNORECASE)
            ):
                seen.add(url)
                urls.append(url)
        offset = max(0, int(checkpoint.get("offset", 0)))
        limit = max(1, int(checkpoint.get("limit", len(urls))))
        selected = urls[offset : offset + limit]
        return (
            [{"official_url": url} for url in selected],
            {**checkpoint, "offset": offset + len(selected), "total": len(urls)},
        )

    @staticmethod
    def _plain(value: str) -> str:
        return re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", value))).strip()

    @classmethod
    def _parse_page(cls, url: str) -> dict | None:
        html = cls._get(url).decode("utf-8", "replace")
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, flags=re.IGNORECASE | re.DOTALL)
        if h1 is None:
            return None
        reference = cls._plain(h1.group(1)).upper()
        final_segment = url.rstrip("/").rsplit("/", 1)[-1]
        if not reference or re.sub(r"[^A-Z0-9]", "", reference) != re.sub(r"[^A-Z0-9]", "", final_segment.upper()):
            return None
        details: dict[str, str] = {}
        for key_html, value_html in re.findall(
            r"<dt[^>]*>(.*?)</dt>\s*<dd[^>]*>(.*?)</dd>",
            html,
            flags=re.IGNORECASE | re.DOTALL,
        ):
            key = cls._plain(key_html)
            value = cls._plain(value_html)
            if key and value:
                details[key] = value
        if not details:
            return None
        specifications: dict[str, object] = {}
        case_size = details.get("Case Size", "")
        dimensions = {
            "case_thickness_mm": r"Thickness\s*:\s*([0-9.]+)\s*mm",
            "case_diameter_mm": r"Diameter\s*:\s*([0-9.]+)\s*mm",
            "lug_to_lug_mm": r"Lug-to-lug\s*:\s*([0-9.]+)\s*mm",
        }
        for field, pattern in dimensions.items():
            match = re.search(pattern, case_size, flags=re.IGNORECASE)
            if match:
                specifications[field] = float(match.group(1))
        lug = details.get("Distance between lugs", "")
        lug_match = re.search(r"([0-9.]+)", lug)
        if lug_match:
            specifications["lug_width_mm"] = float(lug_match.group(1))
        string_fields = {
            "Case Material": "case_material",
            "Crystal": "crystal_type",
            "Movement Type": "movement_description",
            "Band Material": "strap_type",
            "Clasp": "buckle_type",
            "Dial Color": "dial_color",
        }
        for source_key, target_key in string_fields.items():
            if details.get(source_key):
                specifications[target_key] = details[source_key]
        water = details.get("Water Resistance", "")
        water_match = re.search(r"(\d+)\s*m\b", water, flags=re.IGNORECASE)
        if water_match:
            specifications["water_resistance_m"] = int(water_match.group(1))
        power_match = re.search(r"([0-9.]+)\s*hours?", details.get("Power reserve", ""), re.IGNORECASE)
        if power_match:
            specifications["power_reserve_hours"] = float(power_match.group(1))
        weight_match = re.search(r"([0-9.]+)\s*g", details.get("Weight", ""), re.IGNORECASE)
        if weight_match:
            specifications["weight_g"] = float(weight_match.group(1))
        feature_text = details.get("Features", "")
        if "unidirectional rotating bezel" in feature_text.casefold():
            specifications["bezel_type"] = "Unidirectional rotating bezel"
        if "screw-down crown" in feature_text.casefold():
            specifications["crown_type"] = "Screw-down crown"
        functions = [
            details[key]
            for key in ("Functions", "Features")
            if details.get(key)
        ]
        if functions:
            specifications["functions_text"] = " · ".join(dict.fromkeys(functions))
        excluded = {"Case Size", "Distance between lugs", *string_fields}
        extra = {key: value for key, value in details.items() if key not in excluded}
        if extra:
            specifications["extra_specs"] = extra
        collection = url.rstrip("/").split("/")[-2]
        return {
            "brand": cls.brand_name,
            "collection": collection.replace("-", " ").title(),
            "model_name": reference,
            "reference_number": reference,
            "official_url": url,
            "source_url": url,
            "specifications": specifications,
            "movement_manufacturer": cls.brand_name,
            "movement_caliber": details.get("Caliber Number"),
            "movement_type": details.get("Movement Type"),
            "data_completeness": "CORE_COMPLETE" if len(specifications) >= 5 else "PARTIAL",
        }

    async def discover_references(self, model: dict, checkpoint: dict) -> tuple[list[dict], dict]:
        record = await asyncio.to_thread(self._parse_page, model["official_url"])
        return ([record] if record else []), checkpoint

    async def fetch_specifications(self, reference: dict) -> dict | None:
        return reference.get("specifications")

    async def fetch_media_candidates(self, reference: dict) -> list[dict]:
        return []


class OrientOfficialCatalogProvider:
    """Read Orient references and labelled specifications from its sitemap."""

    name = "OrientOfficialCatalogProvider"
    brand_name = "Orient"
    product_sitemap = "https://orient-watch.com/sitemap.xml"
    user_agent = "WatchBuilderCatalog/1.0 (+official catalog import)"
    capabilities = WatchCatalogCapabilities(
        discover_collections=True,
        discover_models=True,
        discover_references=True,
        fetch_specifications=True,
        rate_limit_per_minute=30,
        request_delay_seconds=2.0,
    )

    @classmethod
    def _get(cls, url: str) -> bytes:
        request = Request(url, headers={"User-Agent": cls.user_agent})
        with urlopen(request, timeout=35) as response:
            return response.read()

    async def discover_collections(self, checkpoint: dict) -> tuple[list[dict], dict]:
        return [{"name": "Official current catalog", "sitemap_url": self.product_sitemap}], checkpoint

    async def discover_models(self, collection: dict, checkpoint: dict) -> tuple[list[dict], dict]:
        payload = await asyncio.to_thread(self._get, collection["sitemap_url"])
        root = ElementTree.fromstring(payload)
        urls: list[str] = []
        seen: set[str] = set()
        for element in root.iter():
            url = element.text
            if not element.tag.endswith("loc") or not url or url in seen:
                continue
            path = [part for part in url.split("?")[0].split("/") if part][2:]
            if (
                len(path) >= 5
                and path[0:3] == ["en", "orient", "collection"]
                and re.fullmatch(r"[A-Z]{1,4}-[A-Z0-9-]+", path[-1], re.IGNORECASE)
            ):
                seen.add(url)
                urls.append(url)
        offset = max(0, int(checkpoint.get("offset", 0)))
        limit = max(1, int(checkpoint.get("limit", len(urls))))
        selected = urls[offset : offset + limit]
        return (
            [{"official_url": url} for url in selected],
            {**checkpoint, "offset": offset + len(selected), "total": len(urls)},
        )

    @staticmethod
    def _plain(value: str) -> str:
        return re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", value))).strip()

    @classmethod
    def _parse_page(cls, url: str) -> dict | None:
        html = cls._get(url).decode("utf-8", "replace")
        h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, flags=re.IGNORECASE | re.DOTALL)
        if h1 is None:
            return None
        reference = cls._plain(h1.group(1)).upper()
        final_segment = url.rstrip("/").rsplit("/", 1)[-1].upper()
        if reference != final_segment:
            return None
        details: dict[str, str] = {}
        for row_html in re.findall(
            r"<tr[^>]*>(.*?)</tr>", html, flags=re.IGNORECASE | re.DOTALL
        ):
            key_match = re.search(
                r"<th[^>]*>(.*?)</th>", row_html, flags=re.IGNORECASE | re.DOTALL
            )
            value_match = re.search(
                r"<td[^>]*>(.*?)</td>", row_html, flags=re.IGNORECASE | re.DOTALL
            )
            if key_match is None or value_match is None:
                continue
            key = cls._plain(key_match.group(1))
            value = cls._plain(value_match.group(1))
            if key and value:
                details[key] = value
        if not details.get("Movement") or not details.get("Calibre Code"):
            return None
        specifications: dict[str, object] = {}
        numeric_fields = {
            "Case Size (Width)": "case_diameter_mm",
            "Case Size (Height)": "case_length_mm",
            "Case Size (Thickness)": "case_thickness_mm",
            "Power Reserve (Mechanical)": "power_reserve_hours",
            # Orient publishes the fitting dimension as "Strap Width" rather
            # than "Lug Width". Keep the exact source label in provenance, but
            # normalize the explicit millimetre value for compatibility rules.
            "Strap Width": "lug_width_mm",
        }
        for source_key, target_key in numeric_fields.items():
            match = re.search(r"([0-9.]+)", details.get(source_key, ""))
            if match:
                specifications[target_key] = float(match.group(1))
        string_fields = {
            "Movement": "movement_description",
            "Case Material (Body)": "case_material",
            "Case Material (Bezel)": "bezel_material",
            "Glass Material (Front)": "crystal_type",
            "Strap Material": "strap_type",
            "Strap Colour": "strap_color",
            "Strap buckle": "buckle_type",
            "Buckle": "buckle_type",
            "Dial Colour": "dial_color",
        }
        for source_key, target_key in string_fields.items():
            if details.get(source_key):
                specifications[target_key] = details[source_key]
        water_match = re.search(r"(\d+)\s*m\b", details.get("Water Resistance", ""), re.IGNORECASE)
        if water_match:
            specifications["water_resistance_m"] = int(water_match.group(1))
        weight_match = re.search(r"([0-9.]+)", details.get("Weight", ""))
        if weight_match:
            specifications["weight_g"] = float(weight_match.group(1))
        function_labels = (
            "Automatic",
            "Hand-Winding",
            "Second Hand Halt Mechanism",
            "Date Indicator",
            "Day Indicator",
            "Luminous Light",
            "Magnetic Resistance",
            "Other Details",
        )
        functions = [
            f"{key}: {details[key]}"
            for key in function_labels
            if details.get(key)
        ]
        if functions:
            specifications["functions_text"] = " · ".join(functions)
        excluded = {*numeric_fields, *string_fields, "Water Resistance", "Weight"}
        extra = {key: value for key, value in details.items() if key not in excluded}
        if extra:
            specifications["extra_specs"] = extra
        path = [part for part in url.split("?")[0].split("/") if part][2:]
        collection = path[3].replace("-", " ").title() if len(path) > 3 else None
        return {
            "brand": cls.brand_name,
            "collection": collection,
            "model_name": reference,
            "reference_number": reference,
            "official_url": url,
            "source_url": url,
            "specifications": specifications,
            "movement_manufacturer": cls.brand_name,
            "movement_caliber": details["Calibre Code"].removeprefix("Cal."),
            "movement_type": details["Movement"],
            "data_completeness": "CORE_COMPLETE" if len(specifications) >= 5 else "PARTIAL",
        }

    async def discover_references(self, model: dict, checkpoint: dict) -> tuple[list[dict], dict]:
        record = await asyncio.to_thread(self._parse_page, model["official_url"])
        return ([record] if record else []), checkpoint

    async def fetch_specifications(self, reference: dict) -> dict | None:
        return reference.get("specifications")

    async def fetch_media_candidates(self, reference: dict) -> list[dict]:
        return []

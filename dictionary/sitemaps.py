from pathlib import Path

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import get_resolver, reverse
from django.urls.exceptions import NoReverseMatch
from django.urls.resolvers import URLPattern, URLResolver


EXCLUDED_NAMES = {
    # Awaiting approval for publication.
    "riddlejam_privacy",

    # APIs / AJAX endpoints
    "gai_api",
    "get_next_word",

    # Pages currently returning errors
    "glass_eleven",
    "the_fabric_of_reality",

    # Add infrastructure routes here if they are named
    "sitemap",
    "robots",
}


class StaticViewSitemap(Sitemap):
    """Expose public, indexable Wordier pages."""

    def items(self):
        items = self._static_routes()

        # Dynamic reading pages
        items.extend(
            self._template_routes("classic-books", "classic_book")
        )
        items.extend(
            self._template_routes("summaries", "summary_book")
        )

        return items

    def _static_routes(self):
        routes = []
        locations = set()

        for name in self._named_routes(get_resolver().url_patterns):
            if name in EXCLUDED_NAMES:
                continue

            try:
                location = reverse(name)
            except NoReverseMatch:
                # Skip routes requiring parameters.
                # Dynamic content routes are added explicitly above.
                continue

            # Never publish admin/API routes.
            if location.startswith(("/admin/", "/api/")):
                continue

            # Avoid duplicate URLs with different route names.
            if location in locations:
                continue

            locations.add(location)
            routes.append(name)

        return routes

    def _named_routes(self, patterns, namespace=""):
        for pattern in patterns:

            if isinstance(pattern, URLResolver):
                child_namespace = namespace

                if pattern.namespace:
                    child_namespace = ":".join(
                        part
                        for part in (namespace, pattern.namespace)
                        if part
                    )

                yield from self._named_routes(
                    pattern.url_patterns,
                    child_namespace,
                )

            elif isinstance(pattern, URLPattern) and pattern.name:
                yield ":".join(
                    part
                    for part in (namespace, pattern.name)
                    if part
                )

    def _template_routes(self, folder, route_name):
        template_dir = (
            Path(settings.BASE_DIR)
            / "reading"
            / "templates"
            / folder
        )

        return [
            (route_name, template.stem)
            for template in sorted(template_dir.glob("*.html"))
            if not template.stem.startswith("_")
        ]

    def location(self, item):
        if isinstance(item, tuple):
            route_name, book_name = item

            return reverse(
                route_name,
                kwargs={"book_name": book_name},
            )

        return reverse(item)

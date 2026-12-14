# SPDX-FileCopyrightText: Copyright (c) 2026, NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from docutils import nodes
from sphinx.config import eval_config_file

from extensions import rapids_docs
from extensions.rapids_docs import api, lifecycle, notices, platform_support, releases, urls
from extensions.rapids_docs import data as portal_data
from extensions.rapids_docs.routes import _version_tuple

ROOT = Path(__file__).resolve().parents[1]
APP = SimpleNamespace(srcdir=str(ROOT))


def test_api_docs() -> None:
    data = portal_data._load_data(APP)
    stable_version = data["releases"]["stable"]["version"]
    nightly_version = data["releases"]["nightly"]["version"]
    legacy_version = data["releases"]["legacy"]["version"]

    rendered = api._api_docs(data, "apis")
    cudf_latest = "[Latest](https://docs.nvidia.com/cudf/latest/)"
    cudf_stable = f"[{stable_version}](https://docs.nvidia.com/cudf/{stable_version}/)"
    cudf_legacy = f"[{legacy_version}](https://docs.nvidia.com/cudf/{legacy_version}/)"
    assert "[Nightly (" not in rendered
    assert "[Stable (" not in rendered
    assert "[Legacy (" not in rendered
    assert cudf_latest in rendered
    assert cudf_stable in rendered
    assert cudf_legacy in rendered
    assert "https://docs.nvidia.com/cuml/latest/" in rendered
    assert "https://docs.nvidia.com/cugraph/latest/" in rendered
    assert "https://docs.nvidia.com/rmm/latest/" in rendered
    assert "https://docs.nvidia.com/nvforest/latest/" in rendered
    assert "https://docs.nvidia.com/dask-cudf/latest/" in rendered
    assert "https://docs.nvidia.com/cudf/latest/java/" in rendered
    assert "https://docs.nvidia.com/cucim/latest/" in rendered
    assert "https://docs.nvidia.com/kvikio/latest/" in rendered
    assert "https://docs.nvidia.com/raft/latest/" in rendered
    assert "https://docs.nvidia.com/dask-cuda/latest/" in rendered
    assert "https://docs.nvidia.com/rapidsmpf/latest/" in rendered
    assert rendered.count("[Documentation](https://docs.nvidia.com/cuvs/)") == 1
    assert "::::{grid} 1 1 1 1" in rendered
    assert ":::{grid-item-card} cuDF" in rendered
    assert "**Documentation:**" in rendered
    assert "[GitHub]" in rendered
    assert "DOCS" not in rendered
    assert rendered.index(cudf_latest) < rendered.index(cudf_stable)
    assert rendered.index(cudf_stable) < rendered.index(cudf_legacy)

    libs = api._api_docs(data, "libs")
    assert "https://docs.nvidia.com/rapids-cmake/latest/" in libs
    assert "https://docs.nvidia.com/cudf/latest/libcudf/" in libs
    assert "https://docs.nvidia.com/kvikio/latest/cpp/" in libs
    assert "https://docs.nvidia.com/rapidsmpf/latest/cpp/" in libs
    if tuple(map(int, stable_version.split("."))) <= (26, 8):
        assert f"[{stable_version}](https://docs.rapids.ai/api/libcudf/{stable_version}/)" in libs
        assert f"[{stable_version}](https://docs.rapids.ai/api/libkvikio/{stable_version}/)" in libs
        assert (
            f"[{stable_version}](https://docs.rapids.ai/api/librapidsmpf/{stable_version}/)" in libs
        )
    else:
        assert f"[{stable_version}](https://docs.nvidia.com/cudf/{stable_version}/libcudf/)" in libs
        assert f"[{stable_version}](https://docs.nvidia.com/kvikio/{stable_version}/cpp/)" in libs
        assert (
            f"[{stable_version}](https://docs.nvidia.com/rapidsmpf/{stable_version}/cpp/)" in libs
        )
    assert f"/{nightly_version}/" not in rendered + libs

    inactive = api._api_docs(data, "inactive-projects")
    inactive_project = next(
        project
        for project in data["docs"]["inactive-projects"].values()
        if not project.get("hidden", False) and project["versions"].get("stable") == 1
    )
    inactive_version = api._version_label(inactive_project, "stable", data["releases"])
    assert f"[{inactive_version}]" in inactive
    assert "/legacy/" not in rendered + libs + inactive


def test_platform_support_order() -> None:
    releases = portal_data._load_data(APP)["platform_support"]["releases"]
    versions = [release["version"] for release in releases]
    assert versions == sorted(versions, key=_version_tuple, reverse=True)
    for release in releases:
        assert release["python"] == sorted(release["python"], key=_version_tuple)
        majors = [cuda["major"] for cuda in release["cuda"]]
        assert majors == sorted(majors)


def test_platform_support() -> None:
    data = portal_data._load_data(APP)
    platform = platform_support._platform_support(data)
    platform_release = data["platform_support"]["releases"][0]
    assert f"RAPIDS {platform_release['version']}" in platform
    assert f"CUDA {platform_release['cuda'][0]['major']}" in platform
    assert 'class="fas fa-desktop"' in platform
    assert 'class="fab fa-linux"' in platform
    assert 'class="fab fa-windows"' in platform
    assert 'class="fab fa-python"' in platform
    assert 'class="fas fa-microchip"' in platform
    assert 'class="fas fa-hammer"' in platform
    for release in data["platform_support"]["releases"]:
        anchor = f"#rapids-{str(release['version']).replace('.', '-')}"
        if release.get("nightly"):
            anchor += "-nightly"
        assert anchor in platform


def test_release_schedules() -> None:
    data = portal_data._load_data(APP)
    nightly_version = data["releases"]["nightly"]["version"]
    schedules = releases._current_schedules(data)
    assert f"Release v{nightly_version} Schedule" in schedules
    assert "PROPOSED" in schedules
    previous_version = data["previous_releases"][0]["version"]
    assert f"Release v{previous_version} Schedule" in releases._previous_schedules(data)


def test_standard_jinja_syntax_and_raw_blocks() -> None:
    app = SimpleNamespace(srcdir=str(ROOT))
    app.rapids_portal_data = portal_data._load_data(app)
    template = lifecycle._jinja_environment(app).from_string(
        "{{ releases.stable.version }}\n{% raw %}${{ matrix.PY_VER }}{% endraw %}\n"
    )

    rendered = template.render(lifecycle._context(app))
    stable_version = app.rapids_portal_data["releases"]["stable"]["version"]

    assert rendered == stable_version + "\n${{ matrix.PY_VER }}\n"


@pytest.mark.parametrize("base_url", [None, "https://docs.rapids.ai/"])
def test_html_baseurl(monkeypatch: pytest.MonkeyPatch, base_url: str | None) -> None:
    monkeypatch.delenv("RAPIDS_DOCS_BASE_URL", raising=False)
    monkeypatch.delenv("DEPLOY_PRIME_URL", raising=False)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    if base_url is not None:
        monkeypatch.setenv("RAPIDS_DOCS_BASE_URL", base_url)

    config = eval_config_file(ROOT / "sphinx" / "conf.py", tags=None)
    assert config["html_baseurl"] == (base_url or "https://docs.nvidia.com/datascience/")


def test_context_defaults_to_nvidia_portal() -> None:
    app = SimpleNamespace(rapids_portal_data={})

    assert lifecycle._context(app)["site_baseurl"] == "https://docs.nvidia.com/datascience/"


def test_toctree_url_rewriting() -> None:
    app = SimpleNamespace(
        config=SimpleNamespace(html_baseurl="https://docs.example.com/datascience/")
    )
    source = ["```{toctree}\n:hidden:\n\nDeployment Guides </deployment/stable/>\n```\n"]

    urls._rewrite_toctree_urls(app, "index", source)

    assert source == [
        "```{toctree}\n:hidden:\n\n"
        "Deployment Guides <https://docs.example.com/datascience/deployment/stable/>\n```\n"
    ]


def test_notice_metadata_and_indexes() -> None:
    data = portal_data._load_data(APP)
    source_notices = list((ROOT / "notices").glob("r[dgs]n[0-9][0-9][0-9][0-9].md"))
    assert len(data["notices"]) == len(source_notices)

    support_notices = notices._notice_table(data, "rsn", source_docname="notices/rsn/index")
    support_notice = next(notice for notice in data["notices"] if notice["notice_type"] == "rsn")
    assert f"RSN {support_notice['notice_id']}" in support_notices
    assert support_notice["title"] in support_notices
    assert f"](../{Path(support_notice['docname']).name}/)" in support_notices
    assert 'class="notice-status-label notice-status-green">Completed</span>' in support_notices

    pinned = notices._notice_table(data, pinned=True)
    pinned_notice = next(notice for notice in data["notices"] if notice.get("notice_pin"))
    assert f"{pinned_notice['notice_type'].upper()} {pinned_notice['notice_id']}" in pinned


def test_notice_status_labels() -> None:
    assert (
        notices._notice_status_label({"notice_status": "Completed", "notice_status_color": "green"})
        == '<span class="notice-status-label notice-status-green">Completed</span>'
    )
    assert (
        notices._notice_status_label(
            {"notice_status": "In Progress", "notice_status_color": "yellow"}
        )
        == '<span class="notice-status-label notice-status-yellow">In Progress</span>'
    )
    assert (
        notices._notice_status_label(
            {"notice_status": "<Unknown>", "notice_status_color": "invalid"}
        )
        == '<span class="notice-status-label notice-status-blue">&lt;Unknown&gt;</span>'
    )


def test_github_alert_conversion() -> None:
    source = "> [!WARNING]\n> Do not report security vulnerabilities publicly!\n"
    converted = lifecycle._convert_github_alerts(source)

    assert converted == ("```{warning}\nDo not report security vulnerabilities publicly!\n```\n")


def test_absolute_url_rewriting() -> None:
    app = SimpleNamespace(
        config=SimpleNamespace(html_baseurl="https://docs.example.com/datascience/")
    )
    reference = nodes.reference("", "Guide", refuri="/user-guide/")
    raw = nodes.raw(
        "", '<a href="/notices/feed.xml"><img src="/assets/rss.svg"></a>', format="html"
    )
    doctree = nodes.container("", reference, raw)

    urls._rewrite_absolute_urls(app, doctree, "index")

    assert reference["refuri"] == "https://docs.example.com/datascience/user-guide/"
    assert (
        raw.astext()
        == '<a href="https://docs.example.com/datascience/notices/feed.xml"><img src="https://docs.example.com/datascience/assets/rss.svg"></a>'
    )


@pytest.mark.parametrize("version_name", ["stable", "nightly"])
def test_api_documentation_url_rewriting(version_name: str) -> None:
    app = SimpleNamespace(
        config=SimpleNamespace(html_baseurl="https://docs.nvidia.com/datascience/"),
        rapids_portal_data=portal_data._load_data(APP),
    )
    migrated = nodes.reference(
        "",
        "cuDF guide",
        refuri=f"/api/cudf/{version_name}/user_guide/10min/?source=portal#intro",
    )
    unmigrated = nodes.reference(
        "",
        "UCXX guide",
        refuri=f"/api/ucxx/{version_name}/user_guide/",
    )
    doctree = nodes.container("", migrated, unmigrated)

    urls._rewrite_absolute_urls(app, doctree, "user-guide/index")

    target_version = (
        "latest"
        if version_name == "nightly"
        else app.rapids_portal_data["releases"]["stable"]["version"]
    )
    assert migrated["refuri"] == (
        f"https://docs.nvidia.com/cudf/{target_version}/user_guide/10min/?source=portal#intro"
    )
    ucxx_version = (
        "nightly"
        if version_name == "nightly"
        else app.rapids_portal_data["releases"]["stable"]["ucxx_version"]
    )
    assert unmigrated["refuri"] == f"https://docs.rapids.ai/api/ucxx/{ucxx_version}/user_guide/"


def test_theme_url_rewriting() -> None:
    app = SimpleNamespace(
        config=SimpleNamespace(html_baseurl="https://docs.example.com/datascience/")
    )
    context = {
        "pathto": lambda *args, **kwargs: "/_static/theme.css",
        "css_tag": lambda css: '<link href="/_static/theme.css">',
        "js_tag": lambda js: '<script src="/_static/theme.js"></script>',
        "toctree": lambda **kwargs: '<a href="/install/">Installation Guide</a>',
        "favicon_url": "/_static/favicon.png",
    }

    urls._rewrite_theme_urls(app, "index", "page.html", context, None)

    assert context["pathto"]("_static/theme.css", resource=True) == (
        "https://docs.example.com/datascience/_static/theme.css"
    )
    assert (
        context["css_tag"](None)
        == '<link href="https://docs.example.com/datascience/_static/theme.css">'
    )
    assert (
        context["js_tag"](None)
        == '<script src="https://docs.example.com/datascience/_static/theme.js"></script>'
    )
    assert context["toctree"]() == (
        '<a href="https://docs.example.com/datascience/install/">Installation Guide</a>'
    )
    assert context["favicon_url"] == "https://docs.example.com/datascience/_static/favicon.png"


def test_extension_setup() -> None:
    connections = []
    app = SimpleNamespace(connect=lambda event, callback: connections.append((event, callback)))

    metadata = rapids_docs.setup(app)

    assert [event for event, _ in connections] == [
        "builder-inited",
        "source-read",
        "source-read",
        "doctree-resolved",
        "html-page-context",
        "build-finished",
        "build-finished",
    ]
    assert metadata == {
        "version": "1.0",
        "parallel_read_safe": False,
        "parallel_write_safe": True,
    }

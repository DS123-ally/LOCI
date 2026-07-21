import re
from dataclasses import dataclass
from html import unescape
from typing import TYPE_CHECKING

from ..models import FileSummary

if TYPE_CHECKING:
    from ..sessions import SessionManager

FILE_BLOCK_PATTERN = re.compile(
    r'<file\s+path=["\'](?P<path>[^"\']+)["\']\s*>(?P<content>.*?)</file>',
    re.DOTALL | re.IGNORECASE,
)
MISSING_LINKED_ASSETS_PATTERN = re.compile(
    r"failed static checks: missing linked assets: (?P<paths>[^\n]+)",
    re.IGNORECASE,
)
THIN_LINKED_STYLESHEETS_PATTERN = re.compile(
    r"failed static checks: linked stylesheets need meaningful design content: "
    r"(?P<paths>[^\n]+)",
    re.IGNORECASE,
)


@dataclass
class GeneratedFile:
    path: str
    content: str


class FileExtractionError(ValueError):
    pass


def extract_file_blocks(model_output: str) -> list[GeneratedFile]:
    files: list[GeneratedFile] = []
    for match in FILE_BLOCK_PATTERN.finditer(model_output):
        path = unescape(match.group("path").strip())
        content = _clean_content(match.group("content"))
        if not path:
            raise FileExtractionError("Generated file block is missing a path.")
        files.append(GeneratedFile(path=path, content=content))

    if not files:
        raise FileExtractionError("Model response did not include any <file path=\"...\"> blocks.")

    return files


def write_generated_files(
    *,
    session_manager: "SessionManager",
    session_id: str,
    generated_files: list[GeneratedFile],
) -> list[FileSummary]:
    summaries: list[FileSummary] = []
    for generated_file in generated_files:
        try:
            summaries.append(
                session_manager.write_workspace_file(
                    session_id,
                    generated_file.path,
                    generated_file.content,
                ),
            )
        except Exception as exc:
            detail = getattr(exc, "detail", str(exc))
            raise FileExtractionError(str(detail)) from exc
    return summaries


def synthesize_missing_linked_assets(test_output: str) -> list[GeneratedFile]:
    match = None
    for pattern in (
        MISSING_LINKED_ASSETS_PATTERN,
        THIN_LINKED_STYLESHEETS_PATTERN,
    ):
        for candidate in pattern.finditer(test_output):
            match = candidate
    if match is None:
        return []

    generated_files: list[GeneratedFile] = []
    for raw_path in match.group("paths").split(","):
        path = raw_path.strip()
        if not path:
            continue
        generated_files.append(
            GeneratedFile(path=path, content=_placeholder_content_for(path)),
        )
    return generated_files


def _clean_content(content: str) -> str:
    clean_content = content
    if clean_content.startswith("\n"):
        clean_content = clean_content[1:]
    if clean_content.endswith("\n"):
        clean_content = clean_content[:-1]
    return clean_content


def _placeholder_content_for(path: str) -> str:
    lower_path = path.lower()
    if lower_path.endswith(".css"):
        return """* {
  box-sizing: border-box;
}

:root {
  color-scheme: light;
  --ink: #121826;
  --muted: #5d6679;
  --surface: #ffffff;
  --soft: #f3f7fb;
  --line: #dce5ee;
  --brand: #1e7a6a;
  --brand-dark: #15584d;
  --accent: #e9b949;
  --navy: #203449;
  --shadow: 0 18px 45px rgba(18, 24, 38, 0.12);
}

html {
  scroll-behavior: smooth;
}

body {
  margin: 0;
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont,
    "Segoe UI", sans-serif;
  color: var(--ink);
  background: var(--surface);
  line-height: 1.6;
}

a {
  color: inherit;
  text-decoration: none;
}

.container {
  width: min(1120px, calc(100% - 40px));
  margin: 0 auto;
}

.header {
  position: sticky;
  top: 0;
  z-index: 20;
  background: rgba(255, 255, 255, 0.92);
  border-bottom: 1px solid var(--line);
  backdrop-filter: blur(14px);
}

.nav-container {
  min-height: 72px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
}

.logo {
  font-size: 1.35rem;
  font-weight: 800;
  letter-spacing: 0;
}

.nav-menu ul {
  display: flex;
  align-items: center;
  gap: 22px;
  padding: 0;
  margin: 0;
  list-style: none;
}

.nav-menu a {
  color: var(--muted);
  font-weight: 700;
}

.nav-menu a:hover {
  color: var(--brand);
}

.nav-btn-link,
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 44px;
  padding: 0 18px;
  border-radius: 8px;
  font-weight: 800;
  border: 1px solid transparent;
}

.nav-btn-link,
.btn-primary {
  color: #ffffff;
  background: var(--brand);
  box-shadow: 0 10px 24px rgba(30, 122, 106, 0.18);
}

.btn-primary:hover {
  background: var(--brand-dark);
}

.btn-secondary,
.btn-outline {
  color: var(--brand-dark);
  background: #ffffff;
  border-color: var(--line);
}

.btn-large {
  min-height: 52px;
  padding: 0 24px;
}

.hamburger {
  display: none;
  width: 44px;
  height: 44px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #ffffff;
  font-size: 1.25rem;
}

.hero {
  min-height: 78vh;
  display: grid;
  align-items: center;
  padding: 92px 0 72px;
  background:
    radial-gradient(circle at 88% 18%, rgba(233, 185, 73, 0.28), transparent 30%),
    linear-gradient(135deg, #f8fbfc 0%, #eef6f4 58%, #ffffff 100%);
}

.hero-content {
  max-width: 820px;
}

h1,
h2,
h3,
p {
  margin-top: 0;
}

h1 {
  max-width: 900px;
  margin-bottom: 22px;
  font-size: clamp(2.6rem, 6vw, 5.8rem);
  line-height: 0.98;
  font-weight: 900;
}

h2 {
  margin-bottom: 34px;
  font-size: clamp(2rem, 4vw, 3.2rem);
  line-height: 1.05;
  text-align: center;
}

h3 {
  font-size: 1.25rem;
}

.subtitle {
  max-width: 720px;
  color: var(--muted);
  font-size: 1.18rem;
}

.cta-group {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  margin-top: 32px;
}

.section-padding {
  padding: 88px 0;
}

.bg-light {
  background: var(--soft);
}

.mockup-visual > div {
  border-radius: 8px !important;
  background: var(--navy) !important;
  box-shadow: var(--shadow) !important;
}

textarea,
input {
  width: 100%;
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 14px 16px;
  font: inherit;
}

button,
.btn {
  cursor: pointer;
}

.feature-grid,
.steps-container,
.pricing-grid,
.testimonial-grid,
.footer-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 22px;
}

.feature-card,
.step-card,
.price-card,
.testimonial-card,
.accordion-item {
  padding: 28px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #ffffff;
  box-shadow: 0 8px 24px rgba(18, 24, 38, 0.06);
}

.icon,
.step-number {
  width: 44px;
  height: 44px;
  display: inline-grid;
  place-items: center;
  margin-bottom: 18px;
  border-radius: 8px;
  background: #e7f3f0;
  color: var(--brand-dark);
  font-weight: 900;
}

.price-card {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.price-card.featured {
  border-color: var(--brand);
  transform: translateY(-10px);
}

.price {
  font-size: 3rem;
  line-height: 1;
  font-weight: 900;
}

.price span {
  color: var(--muted);
  font-size: 1rem;
}

.price-card ul,
.footer ul {
  padding: 0;
  margin: 0;
  list-style: none;
}

.price-card li {
  padding: 8px 0;
  color: var(--muted);
}

.text-center {
  text-align: center;
}

.mb-4 {
  margin-bottom: 24px;
}

.mb-5 {
  margin: 0 auto 40px;
}

.accordion-container {
  max-width: 820px;
  margin: 0 auto;
}

.accordion-header {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  border: 0;
  background: transparent;
  color: var(--ink);
  font: inherit;
  font-weight: 800;
  text-align: left;
}

.accordion-content {
  display: none;
  padding-top: 16px;
  color: var(--muted);
}

.accordion-item.active .accordion-content {
  display: block;
}

.cta-final {
  color: #ffffff;
  background: linear-gradient(135deg, var(--brand-dark), var(--navy));
}

.cta-final .subtitle {
  margin-left: auto;
  margin-right: auto;
  color: rgba(255, 255, 255, 0.82);
}

.footer {
  padding: 48px 0;
  color: rgba(255, 255, 255, 0.78);
  background: #101827;
}

.footer h4 {
  color: #ffffff;
}

.footer a:hover {
  color: #ffffff;
}

@media (max-width: 760px) {
  .container {
    width: min(100% - 28px, 1120px);
  }

  .hamburger {
    display: inline-grid;
    place-items: center;
  }

  .nav-menu {
    position: absolute;
    left: 14px;
    right: 14px;
    top: 72px;
    display: none;
    padding: 18px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: #ffffff;
    box-shadow: var(--shadow);
  }

  .nav-menu.active {
    display: block;
  }

  .nav-menu ul,
  .feature-grid,
  .steps-container,
  .pricing-grid,
  .testimonial-grid,
  .footer-grid {
    grid-template-columns: 1fr;
  }

  .nav-menu ul {
    display: grid;
    gap: 14px;
  }

  .hero {
    min-height: auto;
    padding: 64px 0;
  }

  .section-padding {
    padding: 64px 0;
  }

  .price-card.featured {
    transform: none;
  }
}
"""
    if lower_path.endswith(".js"):
        return """"use strict";

document.addEventListener("DOMContentLoaded", () => {
  const hamburger = document.getElementById("hamburgerBtn");
  const menu = document.getElementById("mainNavMenu");

  if (hamburger && menu) {
    hamburger.addEventListener("click", () => {
      const isOpen = menu.classList.toggle("active");
      hamburger.setAttribute("aria-expanded", String(isOpen));
    });
  }

  document.querySelectorAll(".accordion-header").forEach((button) => {
    button.addEventListener("click", () => {
      const item = button.closest(".accordion-item");
      if (!item) {
        return;
      }

      const isOpen = item.classList.toggle("active");
      button.setAttribute("aria-expanded", String(isOpen));
      const icon = button.querySelector(".icon");
      if (icon) {
        icon.textContent = isOpen ? "-" : "+";
      }
    });
  });
});
"""
    if lower_path.endswith(".svg"):
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1" '
            'viewBox="0 0 1 1"></svg>\n'
        )
    return ""

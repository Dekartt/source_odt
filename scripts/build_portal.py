import base64
import html
import json
import os

ROOT = r"C:\Users\1111\3in1_docs"
SPEC_PATH = os.path.join(ROOT, "docs", "docs_spec.json")
DIST_DIR = os.path.join(ROOT, "dist")

STEP_SCREENS = {
    "M01_S01": [
        ("assets/screens/M01/M01_S01_1_launcher.png", "Главное окно комплекса 3in1: кнопка «Список отсутствующих»"),
        ("assets/screens/M01/M01_S01_2_services.png", "Первый вход: выбор своих служб и кнопка «Сохранить выбор»"),
    ],
    "M01_S02": [
        ("assets/screens/M01/M01_S02_main.png", "Главное меню Регистратора: «Заполнить сведения об отсутствующих руководителях»"),
    ],
    "M01_S03": [
        ("assets/screens/M01/M01_S03_table.png", "Таблица руководителей служб: поиск, фильтр и кнопка «+»"),
    ],
    "M01_S04": [
        ("assets/screens/M01/M01_S04_1_editor_empty.png", "Карточка периода отсутствия до заполнения"),
        ("assets/screens/M01/M01_S04_2_editor_filled.png", "Заполненная карточка отсутствия и замещения → «Сохранить»"),
    ],
    "M01_S05": [
        ("assets/screens/M01/M01_S05_1_confirm.png", "Добавленный период в списке и синяя кнопка «Подтвердить правильность внесения данных»"),
        ("assets/screens/M01/M01_S05_2_done.png", "Системное уведомление о сохранении данных"),
    ],
}

ROLE_FILTERS = [
    ("all", "Все роли"),
    ("Регистратор", "Регистратор"),
    ("Составитель", "Составитель"),
    ("Секретариат", "Секретариат"),
    ("ОРПСР", "ОРПСР / ПО"),
]


def match_role_tags(roles_list):
    joined = " ".join(roles_list).lower()
    tags = []
    if "регистратор" in joined or "все роли" in joined:
        tags.append("Регистратор")
    if "составитель" in joined or "все роли" in joined:
        tags.append("Составитель")
    if "секретариат" in joined or "все роли" in joined:
        tags.append("Секретариат")
    if "орпср" in joined or "повестк" in joined or "все роли" in joined:
        tags.append("ОРПСР")
    return ",".join(tags)


def to_data_uri(rel_path: str, mime: str) -> str:
    full = os.path.join(DIST_DIR, rel_path.replace("/", os.sep))
    with open(full, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def render_portal(spec, only_module_id=None, embed_media=False) -> str:
    os.makedirs(DIST_DIR, exist_ok=True)
    modules_html = []
    nav_links = []

    modules = spec.get("modules", [])
    if only_module_id:
        modules = [m for m in modules if m["module_id"] == only_module_id]

    for mod in modules:
        mid = mod["module_id"]
        title = mod["title"]
        roles = mod.get("roles", [])
        role_tags = match_role_tags(roles)
        video_rel = f"videos/{mid}.mp4"
        has_video = os.path.isfile(os.path.join(DIST_DIR, video_rel.replace("/", os.sep)))

        badge_cls = "badge-ready" if has_video else "badge-draft"
        badge_txt = "Видео + шпаргалка (готово)" if has_video else "Шпаргалка (видео — после утверждения пилота M01)"

        nav_links.append(
            f'<a href="#mod-{html.escape(mid)}" class="nav-pill" data-roles="{html.escape(role_tags)}">'
            f'<span class="nav-id">{html.escape(mid)}</span> {html.escape(title)}</a>'
        )

        video_block = ""
        if has_video:
            vsrc = to_data_uri(video_rel, "video/mp4") if embed_media else html.escape(video_rel)
            video_block = (
                f'<div class="video-wrap">'
                f'<video controls preload="metadata" playsinline src="{vsrc}"></video>'
                f'</div>'
            )

        steps_html = []
        for idx, step in enumerate(mod.get("steps", []), 1):
            sid = step["step_id"]
            dtitle = step.get("dialog_title") or "Системный шаг"
            cursor_action = step.get("cursor_action", "")
            subtitles = step.get("subtitles", "")
            voiceover = step.get("voiceover", "")
            val_note = step.get("validation_notes", "")
            btns = step.get("button_labels", [])

            btns_html = "".join(f'<span class="btn-chip">{html.escape(b)}</span>' for b in btns)

            imgs_html = ""
            if sid in STEP_SCREENS:
                cards = []
                for rel_img, cap in STEP_SCREENS[sid]:
                    if os.path.isfile(os.path.join(DIST_DIR, rel_img.replace("/", os.sep))):
                        isrc = to_data_uri(rel_img, "image/png") if embed_media else html.escape(rel_img)
                        cards.append(
                            f'<figure class="screen-card">'
                            f'<img src="{isrc}" alt="{html.escape(cap)}" loading="lazy" onclick="openZoom(this.src, this.alt)">'
                            f'<figcaption>{html.escape(cap)}</figcaption>'
                            f'</figure>'
                        )
                if cards:
                    imgs_html = f'<div class="screen-grid">{"".join(cards)}</div>'

            val_html = (
                f'<div class="warn-box"><strong>Важно / проверка:</strong> {html.escape(val_note)}</div>'
                if val_note
                else ""
            )

            steps_html.append(
                f'<article class="step-card" data-search="{html.escape((dtitle + " " + cursor_action + " " + subtitles + " " + " ".join(btns) + " " + val_note).lower())}">'
                f'<div class="step-head">'
                f'<span class="step-num">Шаг {idx}</span>'
                f'<h3>{html.escape(dtitle)}</h3>'
                f'</div>'
                f'<p class="step-sub">{html.escape(subtitles)}</p>'
                f'<p class="step-action"><strong>Действие:</strong> {html.escape(cursor_action)}</p>'
                f'<div class="btn-row">{btns_html}</div>'
                f'{imgs_html}'
                f'{val_html}'
                f'<details class="voice-box"><summary>Текст диктора (полная расшифровка)</summary><p>{html.escape(voiceover)}</p></details>'
                f'</article>'
            )

        roles_badges = "".join(f'<span class="role-chip">{html.escape(r)}</span>' for r in roles)
        modules_html.append(
            f'<section class="module-block" id="mod-{html.escape(mid)}" data-roles="{html.escape(role_tags)}">'
            f'<div class="mod-header">'
            f'<div>'
            f'<div class="mod-meta"><span class="mod-code">{html.escape(mid)}</span>'
            f'<span class="status-badge {badge_cls}">{html.escape(badge_txt)}</span>{roles_badges}</div>'
            f'<h2>{html.escape(title)}</h2>'
            f'</div>'
            f'</div>'
            f'<div class="summary-box"><strong>Краткая шпаргалка:</strong> {html.escape(mod.get("cheat_sheet_summary", ""))}</div>'
            f'{video_block}'
            f'<div class="steps-list">{"".join(steps_html)}</div>'
            f'</section>'
        )

    filter_btns = "".join(
        f'<button type="button" class="filter-btn{" active" if val == "all" else ""}" data-role="{html.escape(val)}">{html.escape(lbl)}</button>'
        for val, lbl in ROLE_FILTERS
    )

    page = f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>3in1 — Видеоинструкции и офлайн-шпаргалка</title>
<style>
:root {{
  --bg: #eef2f6;
  --card: #ffffff;
  --ink: #172330;
  --muted: #526375;
  --line: #d4dde7;
  --blue: #1f64a6;
  --teal: #39887f;
  --warn-bg: #fff8e6;
  --warn-line: #e6b84c;
}}
* {{ box-sizing: border-box; }}
body {{
  margin: 0;
  font-family: "Segoe UI", "PT Astra Sans", Arial, sans-serif;
  background: var(--bg);
  color: var(--ink);
  line-height: 1.5;
}}
header {{
  background: linear-gradient(135deg, #174e84, #1f64a6);
  color: #fff;
  padding: 22px 24px;
  border-bottom: 4px solid #39887f;
}}
.container {{ max-width: 1180px; margin: 0 auto; }}
header h1 {{ margin: 0 0 6px; font-size: 24px; }}
header p {{ margin: 0; opacity: 0.92; font-size: 14px; }}
.toolbar {{
  position: sticky;
  top: 0;
  z-index: 20;
  background: rgba(255,255,255,0.96);
  border-bottom: 1px solid var(--line);
  padding: 12px 24px;
  backdrop-filter: blur(4px);
}}
.toolbar-inner {{
  max-width: 1180px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  justify-content: space-between;
}}
.filters {{ display: flex; flex-wrap: wrap; gap: 8px; }}
.filter-btn {{
  border: 1px solid var(--line);
  background: #f6f9fc;
  color: var(--ink);
  padding: 7px 14px;
  border-radius: 999px;
  cursor: pointer;
  font-size: 13px;
  font-weight: 600;
}}
.filter-btn.active {{
  background: var(--blue);
  border-color: var(--blue);
  color: #fff;
}}
.search-input {{
  padding: 8px 12px;
  border: 1px solid var(--line);
  border-radius: 8px;
  min-width: 260px;
  font-size: 14px;
}}
main {{ max-width: 1180px; margin: 20px auto 48px; padding: 0 24px; }}
.nav-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
  gap: 10px;
  margin-bottom: 24px;
}}
.nav-pill {{
  display: block;
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 10px 14px;
  text-decoration: none;
  color: var(--ink);
  font-size: 14px;
  font-weight: 600;
}}
.nav-pill:hover {{ border-color: var(--blue); }}
.nav-id {{
  display: inline-block;
  background: var(--blue);
  color: #fff;
  border-radius: 6px;
  padding: 1px 7px;
  margin-right: 6px;
  font-size: 12px;
}}
.module-block {{
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 14px;
  padding: 22px;
  margin-bottom: 26px;
  box-shadow: 0 2px 10px rgba(20, 40, 60, 0.04);
}}
.mod-meta {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 8px; }}
.mod-code {{
  background: var(--blue);
  color: #fff;
  font-weight: 700;
  padding: 3px 10px;
  border-radius: 6px;
  font-size: 13px;
}}
.status-badge {{ font-size: 12px; font-weight: 600; padding: 3px 10px; border-radius: 999px; }}
.badge-ready {{ background: #e3f5ef; color: #16654e; border: 1px solid #9bd8c4; }}
.badge-draft {{ background: #f2f5f8; color: var(--muted); border: 1px solid var(--line); }}
.role-chip {{
  font-size: 12px;
  background: #edf4fc;
  color: #1c558c;
  padding: 3px 9px;
  border-radius: 6px;
}}
.module-block h2 {{ margin: 4px 0 12px; font-size: 20px; }}
.summary-box {{
  background: #f4f8fc;
  border-left: 4px solid var(--blue);
  padding: 12px 14px;
  border-radius: 8px;
  margin-bottom: 16px;
  font-size: 14px;
}}
.video-wrap {{
  margin-bottom: 18px;
  background: #0f1720;
  border-radius: 12px;
  overflow: hidden;
}}
.video-wrap video {{ width: 100%; max-height: 540px; display: block; }}
.steps-list {{ display: grid; gap: 14px; }}
.step-card {{
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 14px 16px;
  background: #fbfcfe;
}}
.step-head {{ display: flex; align-items: center; gap: 10px; margin-bottom: 6px; }}
.step-num {{
  background: var(--teal);
  color: #fff;
  font-weight: 700;
  font-size: 12px;
  padding: 3px 9px;
  border-radius: 6px;
  white-space: nowrap;
}}
.step-head h3 {{ margin: 0; font-size: 16px; }}
.step-sub {{ margin: 6px 0; font-weight: 600; color: var(--blue); }}
.step-action {{ margin: 6px 0 10px; font-size: 14px; }}
.btn-row {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; }}
.btn-chip {{
  background: #e9eef4;
  border: 1px solid #cbd6e2;
  border-radius: 6px;
  padding: 2px 9px;
  font-size: 12px;
  font-weight: 600;
}}
.screen-grid {{
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 12px;
  margin: 10px 0;
}}
.screen-card {{
  margin: 0;
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 8px;
}}
.screen-card img {{
  width: 100%;
  height: auto;
  border-radius: 4px;
  cursor: zoom-in;
  display: block;
}}
.screen-card figcaption {{ font-size: 12px; color: var(--muted); margin-top: 6px; }}
.warn-box {{
  background: var(--warn-bg);
  border-left: 4px solid var(--warn-line);
  padding: 9px 12px;
  border-radius: 6px;
  font-size: 13px;
  margin-top: 8px;
}}
.voice-box {{ margin-top: 8px; font-size: 13px; color: var(--muted); }}
.voice-box summary {{ cursor: pointer; font-weight: 600; }}
.voice-box p {{ margin: 6px 0 0; color: var(--ink); }}
.hidden {{ display: none !important; }}
.lightbox {{
  position: fixed;
  inset: 0;
  background: rgba(12, 20, 28, 0.88);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  z-index: 999;
  padding: 24px;
}}
.lightbox img {{ max-width: 95vw; max-height: 85vh; border-radius: 6px; background: #fff; }}
.lightbox p {{ color: #fff; margin-top: 10px; font-size: 14px; text-align: center; }}
@media (max-width: 680px) {{
  header {{ padding: 14px 14px; }}
  header h1 {{ font-size: 18px; }}
  header p {{ font-size: 13px; }}
  .toolbar {{ padding: 10px 14px; position: static; }}
  .toolbar-inner {{ flex-direction: column; align-items: stretch; }}
  .filters {{ gap: 6px; }}
  .filter-btn {{ padding: 8px 12px; font-size: 13px; flex: 1 1 auto; text-align: center; }}
  .search-input {{ width: 100%; min-width: 0; font-size: 15px; }}
  main {{ padding: 0 10px; margin: 12px auto 32px; }}
  .nav-grid {{ grid-template-columns: 1fr; gap: 8px; }}
  .module-block {{ padding: 14px; border-radius: 10px; }}
  .module-block h2 {{ font-size: 17px; }}
  .step-card {{ padding: 12px; }}
  .step-head {{ flex-wrap: wrap; }}
  .screen-grid {{ grid-template-columns: 1fr; }}
  .video-wrap video {{ max-height: none; }}
}}
</style>
</head>
<body>
<header>
  <div class="container">
    <h1>Комплекс 3in1 — Видеоинструкции и офлайн-шпаргалка</h1>
    <p>Автономный справочник для работы в LibreOffice Writer (полностью без интернета; тестовые ФИО и адреса обезличены).</p>
  </div>
</header>

<div class="toolbar">
  <div class="toolbar-inner">
    <div class="filters">{filter_btns}</div>
    <input type="search" id="searchInput" class="search-input" placeholder="Поиск по кнопке, окну или ошибке...">
  </div>
</div>

<main>
  <div class="nav-grid">{"".join(nav_links)}</div>
  {"".join(modules_html)}
</main>

<div id="lightbox" class="lightbox hidden" onclick="closeZoom()">
  <img id="lightboxImg" src="" alt="">
  <p id="lightboxCap"></p>
</div>

<script>
(function() {{
  var currentRole = "all";
  var searchInput = document.getElementById("searchInput");
  var buttons = document.querySelectorAll(".filter-btn");
  var modules = document.querySelectorAll(".module-block");
  var navs = document.querySelectorAll(".nav-pill");

  function applyFilters() {{
    var q = (searchInput.value || "").trim().toLowerCase();
    modules.forEach(function(mod) {{
      var roles = (mod.getAttribute("data-roles") || "").split(",");
      var roleOk = (currentRole === "all") || roles.indexOf(currentRole) !== -1;
      var steps = mod.querySelectorAll(".step-card");
      var anyStepOk = false;
      steps.forEach(function(st) {{
        var txt = st.getAttribute("data-search") || "";
        var ok = !q || txt.indexOf(q) !== -1;
        st.classList.toggle("hidden", !ok);
        if (ok) anyStepOk = true;
      }});
      var modText = mod.textContent.toLowerCase();
      var showMod = roleOk && (!q || anyStepOk || modText.indexOf(q) !== -1);
      mod.classList.toggle("hidden", !showMod);
    }});
    navs.forEach(function(nav) {{
      var roles = (nav.getAttribute("data-roles") || "").split(",");
      var roleOk = (currentRole === "all") || roles.indexOf(currentRole) !== -1;
      nav.classList.toggle("hidden", !roleOk);
    }});
  }}

  buttons.forEach(function(btn) {{
    btn.addEventListener("click", function() {{
      buttons.forEach(function(b) {{ b.classList.remove("active"); }});
      btn.classList.add("active");
      currentRole = btn.getAttribute("data-role");
      applyFilters();
    }});
  }});
  searchInput.addEventListener("input", applyFilters);
}})();

function openZoom(src, alt) {{
  var lb = document.getElementById("lightbox");
  document.getElementById("lightboxImg").src = src;
  document.getElementById("lightboxCap").textContent = alt || "";
  lb.classList.remove("hidden");
}}
function closeZoom() {{
  document.getElementById("lightbox").classList.add("hidden");
}}
document.addEventListener("keydown", function(e) {{
  if (e.key === "Escape") closeZoom();
}});
</script>
</body>
</html>
"""
    return page


def build_html():
    with open(SPEC_PATH, "r", encoding="utf-8") as f:
        spec = json.load(f)

    out_path = os.path.join(DIST_DIR, "index.html")
    page = render_portal(spec, only_module_id=None, embed_media=False)
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(page)
    print("Generated offline portal:", out_path, f"({len(page)} bytes)")

    portable_path = os.path.join(DIST_DIR, "M01_portable.html")
    portable_page = render_portal(spec, only_module_id="M01", embed_media=True)
    with open(portable_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(portable_page)
    print("Generated smartphone single-file portal:", portable_path, f"({len(portable_page)} bytes)")


if __name__ == "__main__":
    build_html()

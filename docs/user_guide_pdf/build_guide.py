import base64
import html
import os
import re
from pathlib import Path

import pymupdf as fitz
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
REPO_ROOT = BASE_DIR.parent.parent
SCREENSHOTS_DIR = BASE_DIR / "screenshots"
PREVIEW_DIR = REPO_ROOT / "sandbox" / "_pdf_preview"
HTML_PATH = BASE_DIR / "guide_3in1.html"
PDF_PATH = BASE_DIR / "3in1_User_Guide_Interactive.pdf"
TMP_PDF_PATH = BASE_DIR / "_tmp_edge_raw.pdf"

EDGE_PATHS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]

# Inline crisp SVG icons (no external dependencies)
ICON_CAMERA = (
    '<svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/>'
    '<circle cx="12" cy="13" r="4"/></svg>'
)
ICON_DOC = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
    '<polyline points="14 2 14 8 20 8"/></svg>'
)
ICON_LOCK = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<rect x="3" y="11" width="18" height="11" rx="2" ry="2"/>'
    '<path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>'
)
ICON_MAIL = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/>'
    '<polyline points="22,6 12,13 2,6"/></svg>'
)
ICON_WARN = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>'
    '<line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>'
)
ICON_CHECK = (
    '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
    '<polyline points="20 6 9 17 4 12"/></svg>'
)


def btn(label: str, variant: str = "mag") -> str:
    return f'<span class="ui-btn ui-{variant}">«{html.escape(label)}»</span>'


def render_screenshot_slot(filename: str, window_title: str, accent: str, rec_size: str, flex_grow: float = 1.0) -> str:
    png_path = SCREENSHOTS_DIR / filename
    if png_path.is_file():
        b64 = base64.b64encode(png_path.read_bytes()).decode("ascii")
        return (
            f'<div class="shot-box shot-filled border-{accent}" style="flex:{flex_grow} 1 0; min-height:0;">'
            f'<img src="data:image/png;base64,{b64}" alt="{html.escape(window_title)}">'
            f'<div class="shot-cap">Окно {html.escape(window_title)}</div>'
            f'</div>'
        )
    return (
        f'<div class="shot-box shot-placeholder border-{accent}" style="flex:{flex_grow} 1 0; min-height:0;">'
        f'<div class="shot-icon text-{accent}">{ICON_CAMERA}</div>'
        f'<div class="shot-title">{html.escape(window_title)}</div>'
        f'<div class="shot-meta">Место для скриншота · файл <code>screenshots/{html.escape(filename)}</code> · размер {html.escape(rec_size)}</div>'
        f'</div>'
    )


def header_bar(active_tab: str, section_label: str, slide_title: str, accent: str) -> str:
    tabs = [
        ("toc", "Оглавление", "#slide-2"),
        ("start", "Запуск", "#slide-3"),
        ("absent", "Отсутствующие", "#slide-5"),
        ("present", "Присутствующие", "#slide-8"),
        ("povestka", "Повестка", "#slide-10"),
        ("help", "Помощь", "#slide-13"),
    ]
    nav_html = "".join(
        f'<a href="{href}" class="nav-link{" nav-active" if key == active_tab else ""}">{label}</a>'
        for key, label, href in tabs
    )
    return (
        f'<div class="top-bar">'
        f'<div class="brand-wrap">'
        f'<a href="#slide-1" class="brand-pill">3in1</a>'
        f'<div class="crumb"><span class="badge-sec badge-{accent}">{html.escape(section_label)}</span>'
        f'<span class="slide-h1">{html.escape(slide_title)}</span></div>'
        f'</div>'
        f'<nav class="top-nav">{nav_html}</nav>'
        f'</div>'
    )


def footer_bar(slide_num: int, total: int = 14) -> str:
    prev_btn = (
        f'<a href="#slide-{slide_num - 1}" class="foot-btn">← Назад</a>'
        if slide_num > 1
        else '<span class="foot-btn disabled">← Назад</span>'
    )
    next_btn = (
        f'<a href="#slide-{slide_num + 1}" class="foot-btn">Далее →</a>'
        if slide_num < total
        else '<a href="#slide-2" class="foot-btn">К оглавлению ↺</a>'
    )
    return (
        f'<div class="foot-bar">'
        f'<div class="foot-left">Комплекс «3in1» · Интерактивная инструкция (LibreOffice Writer · Windows / Astra Linux)</div>'
        f'<div class="foot-right">{prev_btn}<span class="page-pill">{slide_num} / {total}</span>{next_btn}</div>'
        f'</div>'
    )


def build_slides_html() -> str:
    slides = []

    # SLIDE 1: Cover
    slides.append(f"""
    <section class="slide slide-cover" id="slide-1">
      <div class="cover-glow-bar"></div>
      <div class="cover-main">
        <div class="cover-left">
          <div class="pill-row">
            <span class="badge-sec badge-cyan">LIBREOFFICE WRITER</span>
            <span class="badge-sec badge-mag">WINDOWS &amp; ASTRA LINUX</span>
            <span class="badge-sec badge-lime">14 СЛАЙДОВ · 16:9</span>
          </div>
          <h1 class="cover-title">Комплекс <span class="text-cyan">«3in1»</span><br>Руководство пользователя</h1>
          <p class="cover-lead">Единая инструкция по трём рабочим модулям комплекса, запуску ролевых файлов, обязательным проверкам и действиям при сбоях.</p>
          <div class="cover-actions">
            <a href="#slide-2" class="cta-btn cta-cyan">Открыть оглавление →</a>
            <a href="#slide-3" class="cta-btn cta-outline">Первый запуск</a>
            <a href="#slide-13" class="cta-btn cta-mag">Что делать, если…</a>
          </div>
          <div class="cover-note">
            <strong>Состав рабочей папки:</strong> 4 ролевых файла входа (<code>Registrator.odt</code>, <code>Sostavitel_Absent.odt</code>, <code>Sostavitel_Secretariat.odt</code>, <code>Sostavitel_Povestka (1).odt</code>) + соседняя папка <code>3in1-8_данные/</code>.
          </div>
        </div>
        <div class="cover-right">
          <a href="#slide-5" class="role-card border-cyan">
            <div class="rc-top"><span class="step-num text-cyan">01</span><span class="badge-sec badge-cyan">Модуль «Отсутствующие»</span></div>
            <div class="rc-title">Список отсутствующих руководителей</div>
            <div class="rc-desc">Роли: Регистратор (<code>Registrator.odt</code>) и Составитель (<code>Sostavitel_Absent.odt</code>). Итог: файл <code>.docx</code>.</div>
          </a>
          <a href="#slide-8" class="role-card border-mag">
            <div class="rc-top"><span class="step-num text-mag">02</span><span class="badge-sec badge-mag">Модуль «Присутствующие»</span></div>
            <div class="rc-title">Список присутствующих — Секретариат</div>
            <div class="rc-desc">Роли: Секретариат (<code>Sostavitel_Secretariat.odt</code>) и Подразделения (<code>Registrator.odt</code>). Итог: файл <code>.doc</code>.</div>
          </a>
          <a href="#slide-10" class="role-card border-lime">
            <div class="rc-top"><span class="step-num text-lime">03</span><span class="badge-sec badge-lime">Модуль «Повестка»</span></div>
            <div class="rc-title">Повестка заседания ПО — ОРПСР</div>
            <div class="rc-desc">Роли: Составитель повестки (<code>Sostavitel_Povestka (1).odt</code>) и Подразделения (<code>Registrator.odt</code>). Итог: файл <code>.odt</code>.</div>
          </a>
          <a href="#slide-7" class="role-card border-cyan">
            <div class="rc-top"><span class="step-num text-cyan">04</span><span class="badge-sec badge-cyan">Общий блок · Все модули</span></div>
            <div class="rc-title">Справочник адресатов и рассылка</div>
            <div class="rc-desc">Окна {btn("Общий справочник адресатов", "cyan")} и {btn("Подготовить письмо", "mag")} → полуавтоматическая отправка.</div>
          </a>
        </div>
      </div>
      {footer_bar(1)}
    </section>
    """)

    # SLIDE 2: Interactive Table of Contents + Role Map
    toc_items = [
        ("01", "Обложка и быстрый выбор модуля", "1", "cyan", "slide-1"),
        ("02", "Оглавление и карта ролевых файлов", "2", "cyan", "slide-2"),
        ("03", "Запуск, настройка макросов, Windows / Linux", "3", "cyan", "slide-3"),
        ("04", "Окно выбора «3in1» и правильный выход", "4", "cyan", "slide-4"),
        ("05", "Отсутствующие: Регистратор (ввод и подтверждение)", "5", "cyan", "slide-5"),
        ("06", "Отсутствующие: Составитель (структура, DOCX, ошибки)", "6", "cyan", "slide-6"),
        ("07", "Общий справочник адресатов и рассылка писем", "7", "cyan", "slide-7"),
        ("08", "Присутствующие: Секретариат (дата, № протокола, DOC)", "8", "mag", "slide-8"),
        ("09", "Присутствующие: Подразделения (участие, вопросы)", "9", "mag", "slide-9"),
        ("10", "Повестка ОРПСР: дата ПО и 4 исходных файла", "10", "lime", "slide-10"),
        ("11", "Повестка ОРПСР: ввод подразделений, правило 0–3 дней", "11", "lime", "slide-11"),
        ("12", "Повестка ОРПСР: сборка .odt и частые ошибки", "12", "lime", "slide-12"),
        ("13", "Помощь: «Программа занята» и «Письмо не открылось»", "13", "mag", "slide-13"),
        ("14", "Помощь: «Не создался файл» и заявка в поддержку", "14", "lime", "slide-14"),
    ]
    toc_html = "".join(
        f'<a href="#{target}" class="toc-row border-{acc}">'
        f'<span class="toc-num text-{acc}">{num}</span>'
        f'<span class="toc-txt">{html.escape(title)}</span>'
        f'<span class="toc-pg">Сл. {pg}</span>'
        f'</a>'
        for num, title, pg, acc, target in toc_items
    )
    slides.append(f"""
    <section class="slide" id="slide-2">
      {header_bar("toc", "НАВИГАЦИЯ", "Интерактивное оглавление и карта ролей комплекса «3in1»", "cyan")}
      <div class="body-grid cols-58-42">
        <div class="card card-fill border-cyan">
          <div class="card-h">Быстрый переход к любому слайду (нажмите на строку)</div>
          <div class="toc-grid toc-stretch">{toc_html}</div>
        </div>
        <div class="col-stack">
          <div class="card border-lime" style="flex:1 1 auto;">
            <div class="card-h text-lime">{ICON_DOC} Архитектура файлов (что открывает сотрудник)</div>
            <p class="p-sm">Комплекс состоит из <strong>4 входных ролевых файлов</strong> и общей соседней папки <code>3in1-8_данные/</code>:</p>
            <table class="tbl tbl-lg">
              <tr><th>Ролевой файл</th><th>Кто открывает и доступные права</th></tr>
              <tr><td><code>Registrator.odt</code></td><td>Регистратор / Подразделения: ввод сведений во всех 3 модулях; кнопка {btn("Подготовить письмо", "mag")} скрыта; в «Отсутствующих» структура/порядок только для просмотра.</td></tr>
              <tr><td><code>Sostavitel_Absent.odt</code></td><td>Составитель «Отсутствующие»: полный доступ, структура, сортировка, отчёт DOCX и рассылка.</td></tr>
              <tr><td><code>Sostavitel_Secretariat.odt</code></td><td>Секретариат «Присутствующие»: дата заседания, № протокола, внешние организации, отчёт DOC и рассылка.</td></tr>
              <tr><td><code>Sostavitel_Povestka (1).odt</code></td><td>Составитель ПО «Повестка»: дата ПО, 4 исходных файла, включение должностей, сборка повестки ODT.</td></tr>
            </table>
          </div>
          <div class="card border-cyan">
            <div class="card-h text-cyan">Состав обязательной папки <code>3in1-8_данные/</code></div>
            <ul class="ul-clean">
              <li>Внутренние модули: <code>absent/absent.odt</code>, <code>present/present.odt</code>, <code>povestka/povestka.odt</code> — открываются <strong>только</strong> через свой ролевой файл.</li>
              <li>Общие данные и результаты: <code>Общие_данные/</code> (структура, адресаты, вопросы), <code>Повестки/</code> (готовые <code>.odt</code>), <code>suite_launcher.txt</code>.</li>
            </ul>
          </div>
          <div class="callout call-lime">
            <div class="call-tag text-lime">ВАЖНО · АВТОСНЯТИЕ БЛОКИРОВКИ</div>
            <p>При старте каждый из 4 актуальных ролевых лаунчеров открывается в режиме «только чтение» и сам снимает свой файл блокировки <code>.~lock.&lt;имя&gt;#</code> процедурой <code>SuiteReleaseOwnLock</code>.</p>
          </div>
        </div>
      </div>
      {footer_bar(2)}
    </section>
    """)

    # SLIDE 3: First launch & macro security & Windows vs Linux
    slides.append(f"""
    <section class="slide" id="slide-3">
      {header_bar("start", "ОБЩИЙ СТАРТ", "Первый запуск, безопасность макросов и различия Windows / Astra Linux", "cyan")}
      <div class="body-grid cols-50-50">
        <div class="col-stack">
          <div class="card border-cyan" style="flex:1 1 auto;">
            <div class="card-h text-cyan">Пошаговый запуск и настройка LibreOffice Writer</div>
            <div class="step-list step-spacious">
              <div class="step-item"><span class="st-n text-cyan">01</span><div>Нажмите правой кнопкой мыши по своему ролевому файлу (например, <code>Registrator.odt</code>) → {btn("Открыть с помощью", "cyan")} → {btn("LibreOffice Writer", "cyan")}.</div></div>
              <div class="step-item"><span class="st-n text-cyan">02</span><div>Если появилось окно безопасности макросов — нажмите {btn("Включить макросы", "lime")}.</div></div>
              <div class="step-item"><span class="st-n text-cyan">03</span><div>Если макросы заблокированы и окно комплекса не открылось: откройте {btn("Сервис", "mag")} → {btn("Параметры", "mag")} → {btn("Безопасность", "mag")} → {btn("Безопасность макросов", "mag")} → отметьте уровень {btn("Средний", "lime")} → {btn("ОК", "lime")}.</div></div>
              <div class="step-item"><span class="st-n text-cyan">04</span><div>Полностью закройте документ, откройте его повторно и нажмите {btn("Включить макросы", "lime")}. Окно выбора модуля запустится само.</div></div>
            </div>
          </div>
          <div class="card border-lime">
            <div class="card-h text-lime">Что происходит автоматически при открытии файла</div>
            <ul class="ul-clean">
              <li>Событие открытия документа запускает процедуру <code>Suite.Start</code> в режиме «только чтение».</li>
              <li>Лаунчер снимает собственный <code>.~lock</code>-файл, записывает имя файла входа в <code>3in1-8_данные/suite_launcher.txt</code> и считывает логин ОС (при пустых переменных просит ввести логин вручную).</li>
            </ul>
          </div>
          <div class="callout call-mag">
            <div class="call-tag text-mag">ВНИМАНИЕ · ОБЯЗАТЕЛЬНАЯ ПАПКА</div>
            <p>Рядом с ролевым файлом должна лежать папка <code>3in1-8_данные/</code> (с <code>absent/absent.odt</code>, <code>present/present.odt</code>, <code>povestka/povestka.odt</code>, <code>Общие_данные/</code>). Иначе появится ошибка: <em>«Не найдена рабочая папка 3in1-8_данные или её файлы...»</em></p>
          </div>
        </div>
        <div class="col-stack">
          <div class="card border-mag" style="flex:1 1 auto;">
            <div class="card-h text-mag">Различия Windows и Astra Linux (по коду комплекса)</div>
            <table class="tbl tbl-relaxed">
              <tr><th>Параметр</th><th>Windows</th><th>Astra Linux</th></tr>
              <tr><td>Логин пользователя ОС</td><td>Читается переменная <code>USERNAME</code>. Если пуста — запрос ввода вручную.</td><td>Читаются <code>USER</code>, затем <code>LOGNAME</code>. При отсутствии — ввод вручную.</td></tr>
              <tr><td>Почтовый клиент для рассылки</td><td>Вариант {btn("Почтовая программа Windows по умолчанию", "cyan")} (проверяет ветку реестра для <code>mailto</code> / Outlook).</td><td>Вариант {btn("Evolution", "cyan")} — запуск <code>/usr/bin/evolution</code>.</td></tr>
              <tr><td>Сбор повестки ОРПСР</td><td>Стандартное формирование текста.</td><td>Дополнительно форматируется блок участников (<code>GetGUIType()=4</code>).</td></tr>
              <tr><td>Ярлыки и скрипты <code>.sh/.bat/.desktop</code></td><td colspan="2">В репозитории <code>[уточнить]</code> (не найдены — запуск через контекстное меню файла).</td></tr>
            </table>
          </div>
          <div class="card border-cyan">
            <div class="card-h text-cyan">Если макросы не запустились — быстрая проверка</div>
            <ul class="ul-clean">
              <li>Убедитесь, что выбран уровень безопасности макросов {btn("Средний", "lime")}, а все окна LibreOffice были закрыты перед повторным открытием файла.</li>
              <li>Если появилось окно <em>«3in1 - причина ошибки»</em> (<em>«Не удалось открыть комплекс 3in1...»</em>) — проверьте наличие распакованной папки <code>3in1-8_данные/</code> рядом с ODT и права доступа к ней.</li>
            </ul>
          </div>
          <div class="callout call-cyan">
            <div class="call-tag text-cyan">СОВЕТ</div>
            <p>Выбранные подразделения привязываются к логину ОС — например, к учётной записи <code>Иванов И.И.</code> (файл <code>Служебные_данные/user_&lt;логин&gt;.txt</code>).</p>
          </div>
        </div>
      </div>
      {footer_bar(3)}
    </section>
    """)

    # SLIDE 4: Module Selection Launcher & Proper Exit
    slides.append(f"""
    <section class="slide" id="slide-4">
      {header_bar("start", "ОБЩИЙ СТАРТ", "Выбор модуля «3in1» и правильное завершение работы", "cyan")}
      <div class="body-grid cols-shot-left">
        <div class="col-stack">
          {render_screenshot_slot("01_launcher.png", "«3in1 · Отсутствующие / Секретариат / ОРПСР»", "cyan", "~1240×630 px", 1.0)}
          <div class="card border-cyan">
            <div class="card-h text-cyan">Кликабельные переходы по модулям в этой инструкции</div>
            <div class="mini-links">
              <a href="#slide-5" class="mini-btn border-cyan text-cyan">◷ «Список отсутствующих» → Сл. 5</a>
              <a href="#slide-8" class="mini-btn border-mag text-mag">☷ «... - Секретариат» → Сл. 8</a>
              <a href="#slide-10" class="mini-btn border-lime text-lime">▤ «... - ОРПСР» → Сл. 10</a>
            </div>
          </div>
        </div>
        <div class="col-stack">
          <div class="card border-cyan" style="flex:1 1 auto;">
            <div class="card-h text-cyan">Кнопки окна «3in1 · Отсутствующие / Секретариат / ОРПСР»</div>
            <div class="step-list step-spacious">
              <div class="step-item"><span class="st-n text-cyan">01</span><div>{btn("◷  Список отсутствующих", "cyan")} — сведения об отсутствующих руководителях и замещении (DOCX, скрыто открывает <code>absent/absent.odt</code>).</div></div>
              <div class="step-item"><span class="st-n text-mag">02</span><div>{btn("☷  Повестка заседания и список присутствующих - Секретариат", "mag")} — состав произвольного заседания и вопросы (DOC, скрыто открывает <code>present/present.odt</code>).</div></div>
              <div class="step-item"><span class="st-n text-lime">03</span><div>{btn("▤  Повестка заседания ПО и список присутствующих - ОРПСР", "lime")} — повестка проектного офиса и доклады (ODT, скрыто открывает <code>povestka/povestka.odt</code>).</div></div>
            </div>
          </div>
          <div class="card border-lime" style="flex:1 1 auto;">
            <div class="card-h text-lime">{ICON_LOCK} Как правильно закрывать программу (без «зависаний»)</div>
            <ul class="ul-clean ul-lg">
              <li>Отдельной кнопки «Выход» в интерфейсе <strong>нет</strong> — для выхода нажимайте кнопку {btn("Закрыть", "mag")}.</li>
              <li>Кнопка {btn("Главное окно 3in1", "cyan")} или {btn("Закрыть", "mag")} в меню модуля принудительно выгружает скрытый документ (<code>d.close(True)</code>) и возвращает в лаунчер.</li>
              <li>Внутри форм ввода сначала нажмите {btn("Подтвердить правильность внесения данных", "lime")}, и только потом {btn("Закрыть", "mag")} — иначе появится предупреждение <em>«Есть неподтверждённые изменения...»</em></li>
              <li>Если открывали модуль в обход ролевого лаунчера — выйдет ошибка <em>«Откройте основной ODT комплекса из папки рядом с рабочими данными.»</em></li>
            </ul>
          </div>
        </div>
      </div>
      {footer_bar(4)}
    </section>
    """)

    # SLIDE 5: Absent - Registrator
    slides.append(f"""
    <section class="slide" id="slide-5">
      {header_bar("absent", "ОТСУТСТВУЮЩИЕ", "Роль «Регистратор»: выбор служб, ввод периодов и подтверждение", "cyan")}
      <div class="body-grid cols-shot-right-balanced">
        <div class="col-stack">
          <div class="card border-cyan" style="flex:1 1 auto;">
            <div class="card-h text-cyan">Сценарий Регистратора (<code>Registrator.odt</code> → 5 шагов)</div>
            <div class="step-list">
              <div class="step-item"><span class="st-n text-cyan">01</span><div>Нажмите {btn("◷  Список отсутствующих", "cyan")}. При первом входе в окне {btn("Выбор служб", "cyan")} отметьте свои подразделения и нажмите {btn("Сохранить выбор", "cyan")}. Позже список меняется кнопкой {btn("Скорректировать список руководителей для замещения", "cyan")}.</div></div>
              <div class="step-item"><span class="st-n text-cyan">02</span><div>В меню {btn("Формирование списка отсутствующих руководителей", "cyan")} нажмите {btn("Заполнить сведения об отсутствующих руководителях", "cyan")}.</div></div>
              <div class="step-item"><span class="st-n text-cyan">03</span><div>Найдите руководителя через {btn("Поиск руководителя", "cyan")} или фильтры {btn("Скрыть присутствующих", "cyan")} / {btn("Показать все периоды", "cyan")}. Нажмите {btn("+", "mag")} слева от строки (или поставьте флажок {btn("Отсутствует", "mag")}; для правки периода — {btn("✎", "mag")}).</div></div>
              <div class="step-item"><span class="st-n text-cyan">04</span><div>В карточке {btn("Период отсутствия и замещение", "cyan")} заполните {btn("Отсутствует с", "mag")}, {btn("Отсутствует по", "mag")}, {btn("Причина", "mag")}, {btn("ФИО замещающего", "mag")} (например, <code>Петров Пётр Петрович</code>) и {btn("Должность замещающего", "mag")} → {btn("Сохранить", "lime")}.</div></div>
              <div class="step-item"><span class="st-n text-lime">05</span><div>Обязательно нажмите синюю кнопку {btn("Подтвердить правильность внесения данных", "lime")} (даже если все руководители на месте) и закройте форму кнопкой {btn("Закрыть", "mag")}.</div></div>
            </div>
          </div>
          <div class="card border-mag">
            <div class="card-h text-mag">Правка, удаление периода и частые проверки</div>
            <ul class="ul-clean">
              <li>Для удаления или корректировки сохранённого периода откройте его кнопкой {btn("✎", "mag")} и используйте {btn("Удалить период", "mag")} либо снимите флажок {btn("Отсутствует", "mag")}.</li>
              <li>Ошибки карточки: <em>«Дата окончания должна быть не раньше даты начала.»</em>, <em>«Заполните ФИО и должность замещающего.»</em>, <em>«Укажите причину отсутствия.»</em></li>
            </ul>
          </div>
          <div class="callout call-cyan">
            <div class="call-tag text-cyan">СОВЕТ · ВАКАНСИЯ</div>
            <p>Если в структуре отмечена вакансия, заголовок карточки меняется на <em>«Назначение и. о. на вакантную должность»</em>, а поля <em>«С даты (необяз.)»</em> и <em>«Условие (необяз.)»</em> можно не заполнять.</p>
          </div>
        </div>
        <div class="col-stack">
          {render_screenshot_slot("02_absent_table.png", "«Сведения об отсутствующих руководителях»", "cyan", "~1230×720 px", 1.12)}
          {render_screenshot_slot("03_absent_editor.png", "«Период отсутствия и замещение»", "cyan", "~960×640 px", 1.0)}
        </div>
      </div>
      {footer_bar(5)}
    </section>
    """)

    # SLIDE 6: Absent - Sostavitel + DOCX + Errors
    slides.append(f"""
    <section class="slide" id="slide-6">
      {header_bar("absent", "ОТСУТСТВУЮЩИЕ", "Роль «Составитель»: структура, сортировка, отчёт DOCX и ошибки", "cyan")}
      <div class="body-grid cols-shot-right">
        <div class="col-stack">
          <div class="card border-cyan" style="flex:1 1 auto;">
            <div class="card-h text-cyan">Сценарии Составителя (<code>Sostavitel_Absent.odt</code>)</div>
            <div class="step-list">
              <div class="step-item"><span class="st-n text-cyan">01</span><div><strong>Структура служб:</strong> нажмите {btn("Создать / редактировать структуру служб", "cyan")}. Слева — {btn("Добавить службу", "mag")} / {btn("Изменить", "mag")} / {btn("Удалить", "mag")}; справа — {btn("Добавить строку", "mag")} (первая строка — функциональный руководитель), {btn("Вверх", "mag")} / {btn("Вниз", "mag")}. При вакансии отметьте {btn("Вакантная должность (ФИО будет очищено)", "mag")}. Нажмите {btn("Сохранить структуру", "lime")}.</div></div>
              <div class="step-item"><span class="st-n text-cyan">02</span><div><strong>Порядок строк:</strong> в окне {btn("Порядок сортировки · версия 32", "cyan")} используйте {btn("Вверх", "mag")} / {btn("Вниз", "mag")} или {btn("На место №", "mag")} → {btn("Переместить", "mag")} → {btn("Сохранить порядок сортировки", "lime")}.</div></div>
              <div class="step-item"><span class="st-n text-lime">03</span><div><strong>Отчёт DOCX:</strong> нажмите {btn("Следующая · ДД.ММ.ГГГГ - ДД.ММ.ГГГГ", "lime")}, {btn("Текущая · ДД.ММ.ГГГГ - ДД.ММ.ГГГГ", "lime")} или {btn("Сформировать отчет на даты по выбору", "lime")}. Итоговый файл <code>Список_отсутствующих_ДД.ММ.ГГГГ-ДД.ММ.ГГГГ.docx</code> сохраняется в <code>3in1-8_данные/absent/</code> и открывается сам.</div></div>
            </div>
          </div>
          <div class="card border-mag">
            <div class="card-h text-mag">{ICON_WARN} Частые предупреждения и решения (MsgBox)</div>
            <table class="tbl">
              <tr><th>Сообщение в окне</th><th>Что сделать</th></tr>
              <tr><td><em>«Отметьте хотя бы одну службу.»</em></td><td>Поставить ≥1 галочки в «Выбор служб».</td></tr>
              <tr><td><em>«Дата окончания должна быть не раньше даты начала.»</em></td><td>Исправить даты в карточке отсутствия.</td></tr>
              <tr><td><em>«Есть неподтверждённые изменения. Закрыть форму и отменить их?»</em></td><td>Ответить «Нет» и нажать {btn("Подтвердить правильность внесения данных", "lime")}</td></tr>
              <tr><td><em>«Этот файл уже открыт и содержит несохранённые изменения...»</em></td><td>Закрыть DOCX без сохранения и повторить.</td></tr>
              <tr><td><em>«Введите целый номер строки.»</em> / <em>«Номер должен быть от 1 до N.»</em></td><td>Ввести корректный номер в поле {btn("На место №", "mag")}.</td></tr>
            </table>
          </div>
        </div>
        <div class="col-stack">
          {render_screenshot_slot("04_absent_main.png", "«Формирование списка отсутствующих руководителей»", "cyan", "~1000×730 px", 1.0)}
          <div class="callout call-lime">
            <div class="call-tag text-lime">ВАЖНО · ОГРАНИЧЕНИЯ РЕГИСТРАТОРА</div>
            <p>Для Регистратора (<code>Registrator.odt</code>) окна «Структура служб» и «Порядок сортировки» открываются с пометками <em>«Структура служб — просмотр»</em> и <em>«Только просмотр»</em>, а кнопка {btn("Подготовить письмо", "mag")} скрыта.</p>
          </div>
        </div>
      </div>
      {footer_bar(6)}
    </section>
    """)

    # SLIDE 7: Shared Mailing Directory & Semi-automatic Mail (NO Evolution Screenshot!)
    slides.append(f"""
    <section class="slide" id="slide-7">
      {header_bar("absent", "РАССЫЛКА · ВСЕ 3 МОДУЛЯ", "Общий справочник адресатов и полуавтоматическая подготовка письма", "cyan")}
      <div class="body-grid cols-shot-right">
        <div class="col-stack">
          <div class="card border-cyan" style="flex:1 1 auto;">
            <div class="card-h text-cyan">{ICON_MAIL} Настройка адресатов и сбор письма</div>
            <div class="step-list step-spacious">
              <div class="step-item"><span class="st-n text-cyan">01</span><div><strong>База адресатов:</strong> нажмите {btn("Общий справочник адресатов", "cyan")} (единая база для всех 3 модулей). Кнопками {btn("Добавить", "mag")} / {btn("Изменить", "mag")} введите основной и резервный email (например, <code>user@example.local</code>), выберите {btn("Кому отправлять", "mag")}: <em>«Основной»</em>, <em>«Резервный»</em> или <em>«Оба»</em>, проверьте {btn("Доступен для выбора", "lime")} → {btn("Сохранить запись", "lime")} → {btn("Сохранить список", "lime")}.</div></div>
              <div class="step-item"><span class="st-n text-cyan">02</span><div><strong>Подготовка письма (доступно Составителям/Секретариату):</strong> нажмите {btn("Подготовить письмо", "mag")}. Отметьте нужных получателей или нажмите {btn("Выбрать всех", "cyan")} / {btn("Снять все", "cyan")}.</div></div>
              <div class="step-item"><span class="st-n text-cyan">03</span><div>Отредактируйте тему и текст (шаблон можно запомнить кнопкой {btn("Сохранить текст", "cyan")}), выберите клиент: {btn("Evolution", "cyan")} (Astra Linux) или {btn("Почтовая программа Windows по умолчанию", "cyan")} (Windows) и режим {btn("Полуавтоматическое открытие", "lime")}.</div></div>
              <div class="step-item"><span class="st-n text-lime">04</span><div>Нажмите {btn("Создать письмо", "lime")} и подтвердите открытие почтовой программы.</div></div>
            </div>
          </div>
          <div class="callout call-mag">
            <div class="call-tag text-mag">ВНИМАНИЕ · ПОЧТОВЫЙ КЛИЕНТ</div>
            <p>После нажатия {btn("Создать письмо", "lime")} автоматически откроется окно почтовой программы (<strong>Evolution</strong> в Astra Linux или почтовый клиент Windows) уже со всеми адресами в поле «Кому», темой и текстом. Проверьте письмо, прикрепите файл при необходимости и отправьте вручную (вложения сами не добавляются; SMTP-отправка с паролями отключена и с экранов убрана).</p>
          </div>
        </div>
        <div class="col-stack">
          {render_screenshot_slot("05_mail_dialog.png", "«Подготовить письмо» (внутри модуля 3in1; Evolution не снимается)", "cyan", "~1200×670 px", 1.0)}
          <div class="card border-cyan">
            <div class="card-h text-cyan">Проверка адресов и логов рассылки</div>
            <p class="p-sm" style="margin-bottom:0;">• В адресе обязателен символ <code>@</code>, запрещены пробелы, запятые и угловые скобки — при ошибке появится <em>«Исправьте основной email.»</em> или <em>«Исправьте резервный email.»</em><br>• Отдельной кнопки «Журнал» на экране нет; статус и история попыток пишутся в <code>Служебные_данные/mail_status.txt</code> и <code>mail_journal.tsv</code>.</p>
          </div>
        </div>
      </div>
      {footer_bar(7)}
    </section>
    """)

    # SLIDE 8: Present - Secretariat
    slides.append(f"""
    <section class="slide" id="slide-8">
      {header_bar("present", "ПРИСУТСТВУЮЩИЕ", "Роль «Секретариат»: дата заседания, внешние участники и DOC", "mag")}
      <div class="body-grid cols-shot-right-balanced">
        <div class="col-stack">
          <div class="card border-mag" style="flex:1 1 auto;">
            <div class="card-h text-mag">Работа Секретариата (<code>Sostavitel_Secretariat.odt</code>)</div>
            <div class="step-list">
              <div class="step-item"><span class="st-n text-mag">01</span><div>Нажмите {btn("☷  Повестка заседания и список присутствующих - Секретариат", "mag")}.</div></div>
              <div class="step-item"><span class="st-n text-mag">02</span><div><strong>Дата и № протокола:</strong> нажмите {btn("Дата заседания: ДД.ММ.ГГГГ", "mag")}. В окне {btn("Секретариат · Дата заседания", "mag")} выберите {btn("Дата заседания", "mag")}, впишите {btn("№ протокола", "mag")} и нажмите {btn("Задать дату", "lime")}. Исполнители видят общую дату и сами менять её не могут.</div></div>
              <div class="step-item"><span class="st-n text-mag">03</span><div><strong>Другие организации:</strong> нажмите {btn("Участники других организаций", "mag")} → в окне {btn("Структура участников · Работники других организаций", "mag")} используйте {btn("Добавить", "cyan")} / {btn("Изменить", "cyan")} / {btn("Удалить", "cyan")} и сортировку {btn("Вверх", "cyan")} / {btn("Вниз", "cyan")}. В карточке {btn("Работник другой организации", "mag")} обязательны ФИО и организация (должность можно оставить пустой) → {btn("Сохранить", "lime")}.</div></div>
              <div class="step-item"><span class="st-n text-lime">04</span><div><strong>Формирование DOC:</strong> проверьте {btn("Создать / редактировать структуру служб", "cyan")} и {btn("Порядок сортировки", "cyan")}, затем нажмите {btn("Сформировать список на ДД.ММ.ГГГГ", "lime")}. При наличии подтвердите замену (окно <em>«DOC»</em>).</div></div>
            </div>
          </div>
          <div class="card border-cyan">
            <div class="card-h text-cyan">Правила и проверки Секретариата</div>
            <ul class="ul-clean">
              <li>При незаполненных ФИО или организации во внешнем списке появится <em>«Поля не заполнены»</em>: <em>«Заполните ФИО и организацию. Должность можно оставить пустой.»</em></li>
              <li>Если часть служб не подтвердила данные, выйдет предупреждение <em>«Не подтверждены службы — их участники пока не включены: ...»</em></li>
            </ul>
          </div>
          <div class="callout call-lime">
            <div class="call-tag text-lime">ИТОГОВЫЙ ФАЙЛ DOC И МЕСТО СОХРАНЕНИЯ</div>
            <p>Создаётся документ <code>Список_присутствующих_&lt;ДД.ММ.ГГГГ&gt;.doc</code> (MS Word 97 по шаблону <code>Templates/attendance.doc</code>) в <code>3in1-8_данные/present/</code>; при нехватке прав — папка <code>Work</code> или <code>Temp</code> LibreOffice.</p>
          </div>
        </div>
        <div class="col-stack">
          {render_screenshot_slot("06_present_main.png", "«Повестка заседания и список присутствующих - Секретариат»", "mag", "~1000×730 px", 1.55)}
          {render_screenshot_slot("07_present_date.png", "«Секретариат · Дата заседания»", "mag", "~820×330 px", 1.0)}
        </div>
      </div>
      {footer_bar(8)}
    </section>
    """)

    # SLIDE 9: Present - Units / Registrator + MsgBox
    slides.append(f"""
    <section class="slide" id="slide-9">
      {header_bar("present", "ПРИСУТСТВУЮЩИЕ", "Роль «Подразделения / Регистратор»: участие, вопросы и ошибки", "mag")}
      <div class="body-grid cols-shot-right">
        <div class="col-stack">
          <div class="card border-mag" style="flex:1 1 auto;">
            <div class="card-h text-mag">Ввод сведений подразделением (<code>Registrator.odt</code>)</div>
            <div class="step-list">
              <div class="step-item"><span class="st-n text-mag">01</span><div>Откройте модуль «Секретариат». При первом входе отметьте свои службы в окне {btn("Выбор служб", "cyan")} → {btn("Сохранить выбор", "cyan")}.</div></div>
              <div class="step-item"><span class="st-n text-mag">02</span><div>Нажмите {btn("Заполнить сведения об участниках заседания", "mag")}. При необходимости используйте фильтр {btn("Скрыть отсутствующих", "cyan")} / {btn("Показать всех", "cyan")}.</div></div>
              <div class="step-item"><span class="st-n text-mag">03</span><div>В строке каждого руководителя выберите ровно один из 3 вариантов: {btn("Не участвует", "cyan")}, {btn("Участвует лично", "lime")} или {btn("Участвует заместитель", "mag")} (в этом случае обязательно впишите ФИО замещающего).</div></div>
              <div class="step-item"><span class="st-n text-mag">04</span><div>Если от подразделения есть вопрос — отметьте флажок {btn("Добавить вопрос", "mag")} (при докладе также {btn("С докладом", "mag")}) и введите текст вопроса.</div></div>
              <div class="step-item"><span class="st-n text-lime">05</span><div>Нажмите синюю кнопку {btn("Подтвердить правильность внесения данных", "lime")}, затем {btn("Закрыть", "mag")}.</div></div>
            </div>
          </div>
          <div class="card border-mag">
            <div class="card-h text-mag">{ICON_WARN} Частые ошибки и сообщения (MsgBox)</div>
            <table class="tbl">
              <tr><th>Ошибка</th><th>Решение</th></tr>
              <tr><td><em>«Секретариат изменил дату заседания. Закройте программу и откройте снова...»</em></td><td>Перезапустите модуль, чтобы данные не записались на старую дату.</td></tr>
              <tr><td><em>«Укажите ФИО заместителя для ...»</em></td><td>Впишите ФИО в строке с отметкой {btn("Участвует заместитель", "mag")}.</td></tr>
              <tr><td><em>«Заполните текст вопроса для ...»</em></td><td>Введите текст или снимите флажок {btn("Добавить вопрос", "mag")}.</td></tr>
              <tr><td><em>«Отметьте хотя бы одного присутствующего участника.»</em></td><td>Подтвердите службы с отметкой «Участвует лично» / «Участвует заместитель».</td></tr>
              <tr><td><em>«Не подтверждены службы — их участники пока не включены: ...»</em></td><td>Подразделениям нужно нажать кнопку подтверждения.</td></tr>
            </table>
          </div>
        </div>
        <div class="col-stack">
          {render_screenshot_slot("08_present_form.png", "«Сведения об участниках заседания»", "mag", "~1230×715 px", 1.0)}
          <div class="callout call-cyan">
            <div class="call-tag text-cyan">СОВЕТ · РАЗДЕЛЕНИЕ ВОПРОСОВ</div>
            <p>Вопросы Секретариата хранятся в <code>Общие_данные/question_present_&lt;дата&gt;_&lt;id&gt;.tsv</code> и не пересекаются с вопросами проектного офиса ОРПСР.</p>
          </div>
        </div>
      </div>
      {footer_bar(9)}
    </section>
    """)

    # SLIDE 10: Povestka - Purpose, Roles, Date & 4 Sources
    slides.append(f"""
    <section class="slide" id="slide-10">
      {header_bar("povestka", "ПОВЕСТКА · ОРПСР", "Назначение модуля, дата проектного офиса и 4 исходных файла", "lime")}
      <div class="body-grid cols-shot-right-balanced">
        <div class="col-stack">
          <div class="card border-lime">
            <div class="card-h text-lime">Для чего нужен модуль и кто в нём работает</div>
            <p class="p-sm">Модуль формирует готовую повестку заседания проектного офиса (ОРПСР) в формате <code>.odt</code>, автоматически объединяя корпоративный шаблон, файл должностей, список рассылки и последний Excel замещений с отметками подразделений о присутствии, заместителях и докладах.</p>
            <p class="p-sm" style="margin-bottom:0;"><strong>Роли:</strong> 1) <strong>Составитель повестки проект-офиса (ОРПСР)</strong> — открывает <code>Sostavitel_Povestka (1).odt</code>; 2) <strong>Регистратор / Подразделения</strong> — открывает <code>Registrator.odt</code>.</p>
          </div>
          <div class="card border-lime" style="flex:1 1 auto;">
            <div class="card-h text-lime">Сценарии 1–2 (Составитель): дата ПО и настройка источников</div>
            <div class="step-list">
              <div class="step-item"><span class="st-n text-lime">01</span><div><strong>Дата заседания:</strong> в меню {btn("Повестка заседания ПО и список присутствующих - ОРПСР", "lime")} нажмите {btn("Дата заседания: ДД.ММ.ГГГГ", "lime")} → в окне {btn("ОРПСР · Дата проектного офиса", "lime")} выберите дату и нажмите {btn("Задать дату", "lime")} (поля «№ протокола» в этом модуле нет).</div></div>
              <div class="step-item"><span class="st-n text-lime">02</span><div><strong>4 исходных файла:</strong> внизу главного меню нажмите {btn("Настройки исходных файлов…", "lime")}. В окне {btn("Источники повестки ОРПСР — пути запоминаются", "lime")} задаются: {btn("Список рассылки", "cyan")}, {btn("Папка замещений: последний Excel по изменению", "cyan")}, {btn("Должности", "cyan")}, {btn("Постоянный шаблон повестки", "cyan")}.</div></div>
              <div class="step-item"><span class="st-n text-lime">03</span><div>При переезде файлов в <code>&lt;сетевая_папка&gt;</code> нажмите {btn("Изменить…", "mag")}. Кнопка {btn("Используемые файлы…", "cyan")} показывает сохранённый резерв в <code>agenda_backup/</code>.</div></div>
            </div>
          </div>
          <div class="callout call-cyan">
            <div class="call-tag text-cyan">РЕЗЕРВ ИСТОЧНИКОВ И ВНЕШНИЕ УЧАСТНИКИ</div>
            <p>Копии 4 источников автоматически сохраняются в <code>3in1-8_данные/povestka/Служебные_данные/agenda_backup/</code> и выручают при временной недоступности <code>&lt;сетевая_папка&gt;</code>. Приглашённых гостей можно добавить через {btn("Участники других организаций", "mag")}.</p>
          </div>
        </div>
        <div class="col-stack">
          {render_screenshot_slot("09_povestka_main.png", "«Повестка заседания ПО и список присутствующих - ОРПСР»", "lime", "~1000×730 px", 1.48)}
          {render_screenshot_slot("10_povestka_sources.png", "«Источники повестки ОРПСР — пути запоминаются»", "lime", "~1300×520 px", 1.0)}
        </div>
      </div>
      {footer_bar(10)}
    </section>
    """)

    # SLIDE 11: Povestka - Unit Input, Priority 0-3 days, Sort & Inclusion
    slides.append(f"""
    <section class="slide" id="slide-11">
      {header_bar("povestka", "ПОВЕСТКА · ОРПСР", "Ввод данных подразделениями, порядок, включение и правило 0–3 дней", "lime")}
      <div class="body-grid cols-shot-right">
        <div class="col-stack">
          <div class="card border-lime" style="flex:1 1 auto;">
            <div class="card-h text-lime">Сценарий 3 (Подразделения / Регистратор): участники и доклады</div>
            <div class="step-list">
              <div class="step-item"><span class="st-n text-lime">01</span><div>Нажмите {btn("Участники и доклады на проектном офисе", "lime")} (кнопка <code>cmdFill</code>).</div></div>
              <div class="step-item"><span class="st-n text-lime">02</span><div>Выберите статус: {btn("Не участвует", "cyan")}, {btn("Участвует лично", "lime")} или {btn("Участвует заместитель", "mag")} (при заместителе обязательно заполните ФИО).</div></div>
              <div class="step-item"><span class="st-n text-lime">03</span><div>При наличии доклада отметьте {btn("Добавить вопрос", "mag")} и (при выступлении) {btn("С докладом", "mag")}, впишите текст вопроса.</div></div>
              <div class="step-item"><span class="st-n text-lime">04</span><div>Если нужно перебить Excel замещений, поставьте флажок {btn("Учесть присутствие/замещение руководителя в повестке", "lime")} → нажмите {btn("Подтвердить правильность внесения данных", "lime")} → {btn("Закрыть", "mag")}.</div></div>
            </div>
          </div>
          <div class="card border-cyan">
            <div class="card-h text-cyan">Сценарий 4 (Составитель): сортировка и включение должностей</div>
            <p class="p-sm" style="margin-bottom:0;">В окне {btn("Порядок сортировки", "cyan")} три колонки: {btn("Номер", "cyan")}, {btn("Должность", "cyan")}, {btn("включить в отчет", "lime")}. Для выбора состава откройте {btn("Включение должностей в повестку ОРПСР", "lime")}, отметьте нужные должности (переход {btn("Назад", "mag")} / {btn("Далее", "mag")}), нажмите {btn("Сохранить", "lime")} → {btn("Сохранить порядок сортировки", "lime")}.</p>
          </div>
          <div class="callout call-lime">
            <div class="call-tag text-lime">ОСОБОЕ ПРАВИЛО · ОКНО 0–3 ДНЯ</div>
            <p>Флажок {btn("Учесть присутствие/замещение руководителя в повестке", "lime")} перебивает Excel замещений <strong>только если отметка сохранена в окне от 3 дней до даты заседания до самой даты</strong> (<code>meetingDate - 3 .. meetingDate</code>). Иначе берётся Excel.</p>
          </div>
        </div>
        <div class="col-stack">
          {render_screenshot_slot("11_povestka_form.png", "«Участники и доклады на проектном офисе»", "lime", "~1230×715 px", 1.0)}
          <div class="callout call-cyan">
            <div class="call-tag text-cyan">СОВЕТ · ФАЙЛЫ ВОПРОСОВ</div>
            <p>Вопросы ОРПСР пишутся в <code>question_povestka_&lt;дата&gt;_&lt;id&gt;.tsv</code> и не смешиваются с Секретариатом. Внешние гости добавляются через {btn("Участники других организаций", "mag")}.</p>
          </div>
        </div>
      </div>
      {footer_bar(11)}
    </section>
    """)

    # SLIDE 12: Povestka - Final Generation, Output & Errors
    slides.append(f"""
    <section class="slide" id="slide-12">
      {header_bar("povestka", "ПОВЕСТКА · ОРПСР", "Формирование повестки .odt, место сохранения и ошибки", "lime")}
      <div class="body-grid cols-48-52">
        <div class="col-stack">
          <div class="card border-lime">
            <div class="card-h text-lime">Сценарий 5 (Составитель): итоговая сборка повестки</div>
            <div class="step-list">
              <div class="step-item"><span class="st-n text-lime">01</span><div>Нажмите в правой части главного меню кнопку {btn("Сформировать повестку на ДД.ММ.ГГГГ", "lime")}.</div></div>
              <div class="step-item"><span class="st-n text-lime">02</span><div>В окне прогресса {btn("Формирование повестки ОРПСР", "lime")} пройдут этапы: <em>«Копирование шаблона повестки…»</em>, <em>«Копирование файла должностей…»</em>, <em>«Копирование списка рассылки…»</em>, <em>«Поиск последнего Excel замещений…»</em>, сборка докладчиков и сохранение.</div></div>
              <div class="step-item"><span class="st-n text-lime">03</span><div>В окне {btn("Готово", "lime")} нажмите {btn("ОК", "lime")} — появится путь к файлу и список использованных источников.</div></div>
            </div>
          </div>
          <div class="card border-cyan">
            <div class="card-h text-cyan">{ICON_DOC} Итоговый файл и резервное копирование</div>
            <ul class="ul-clean">
              <li><strong>Формат:</strong> <code>.odt</code> (LibreOffice Writer) на базе корпоративного шаблона.</li>
              <li><strong>Что внутри:</strong> состав участников и замещающих, темы докладов (докладчики выделяются полужирным шрифтом; пометка <em>«без доклада (с докладом)»</em> приводится к корректному виду).</li>
              <li><strong>Куда сохраняется:</strong> папка <code>3in1-8_данные/Повестки/</code> с суффиксом <code>_source_&lt;N&gt;_ACTUAL_...odt</code> (временный файл <code>Повестка_&lt;дата&gt;_source_&lt;N&gt;.odt</code> удаляется сам).</li>
              <li><strong>Резерв:</strong> копии 4 источников сохраняются в <code>povestka/Служебные_данные/agenda_backup/</code> и используются, если <code>&lt;сетевая_папка&gt;</code> недоступна.</li>
            </ul>
          </div>
          <div class="callout call-lime" style="flex:1 1 auto;">
            <div class="call-tag text-lime">ПРИОРИТЕТ ИСТОЧНИКОВ ПРИ СБОРКЕ ПОВЕСТКИ</div>
            <p>1) Ручная отметка подразделения с флажком {btn("Учесть присутствие/замещение руководителя в повестке", "lime")}, сохранённая в окне 0–3 дня до даты ПО → 2) Последний Excel замещений из папки источников → 3) Штатный руководитель из структуры служб.</p>
          </div>
        </div>
        <div class="card border-mag card-fill">
          <div class="card-h text-mag">{ICON_WARN} Частые ошибки и ситуации модуля «Повестка» (MsgBox)</div>
          <table class="tbl tbl-relaxed" style="flex:1 1 auto;">
            <tr><th>Ситуация / сообщение MsgBox</th><th>Причина и точное решение</th></tr>
            <tr><td><em>«Источник недоступен: &lt;сетевая_папка&gt;»</em> / <em>«В папке замещений нет доступных Excel...»</em></td><td>Нет доступа к <code>&lt;сетевая_папка&gt;</code> или в папке замещений пусто. Подключите сеть или перевыберите путь через {btn("Настройки исходных файлов…", "lime")} → {btn("Изменить…", "mag")}.</td></tr>
            <tr><td><em>«Источник пустой или недоступен для чтения (...)»</em></td><td>Повреждён или заблокирован один из 4 файлов источников — проверьте файл на диске и права чтения.</td></tr>
            <tr><td><em>«В Excel есть конфликтующие замещения...»</em></td><td>В исходном Excel найдены противоречивые записи для одной должности — исправьте дубль в Excel и повторите.</td></tr>
            <tr><td><em>«Заполните текст вопроса для ...»</em> / <em>«Не заполнен текст вопроса: ...»</em></td><td>Стоит флажок {btn("Добавить вопрос", "mag")} при пустом тексте. Впишите тему в {btn("Участники и доклады на проектном офисе", "lime")} или снимите флажок и подтвердите данные.</td></tr>
            <tr><td><em>«Укажите ФИО заместителя для ...»</em></td><td>При выборе {btn("Участвует заместитель", "mag")} не указано ФИО — заполните поле и подтвердите.</td></tr>
            <tr><td><em>«Неверная дата. Нужен формат ДД.ММ.ГГГГ.»</em></td><td>Перевыберите дату через {btn("Дата заседания: ...", "lime")} → {btn("ОРПСР · Дата проектного офиса", "lime")}.</td></tr>
            <tr><td><em>«Не подтверждены службы — их участники пока не включены: ...»</em></td><td>Подразделениям нужно нажать {btn("Подтвердить правильность внесения данных", "lime")}.</td></tr>
            <tr><td>Не сработала ручная правка (взялся замещающий из Excel)</td><td>Правка сохранена раньше чем за 3 дня до даты ПО или не поставлен флажок {btn("Учесть присутствие/замещение руководителя в повестке", "lime")}.</td></tr>
            <tr><td>Должность не попала в итоговую повестку</td><td>Проверьте галочку {btn("включить в отчет", "lime")} в {btn("Порядок сортировки", "cyan")} → {btn("Включение должностей в повестку ОРПСР", "lime")}.</td></tr>
            <tr><td><em>«Повестка не сформирована. Этап: &lt;этап&gt;; ошибка &lt;код&gt;...»</em></td><td>Зафиксируйте этап из текста ошибки, закройте открытые повестки в <code>Повестки/</code> и проверьте права на запись.</td></tr>
          </table>
        </div>
      </div>
      {footer_bar(12)}
    </section>
    """)

    # SLIDE 13: Help Part 1 - Program Busy & Email Didn't Open
    slides.append(f"""
    <section class="slide" id="slide-13">
      {header_bar("help", "ПОМОЩЬ · СИТУАЦИИ 1 И 2", "Что делать, если «Программа занята» или «Письмо не открылось»", "mag")}
      <div class="body-grid cols-50-50">
        <div class="col-stack">
          <div class="card border-mag" style="flex:1 1 auto;">
            <div class="card-h text-mag">{ICON_LOCK} Ситуация 1: «Программа занята»</div>
            <p class="p-sm"><strong>Точные сообщения в программе (<code>MsgBox</code>):</strong></p>
            <ul class="ul-clean ul-lg">
              <li><em>«Сведения заняты»</em>: <em>«Одна из выбранных служб сейчас занята другим пользователем или недоступна. Повторите открытие позже. Если проблема не исчезает, обратитесь к администратору.»</em></li>
              <li><em>«Конфликт сохранения»</em>: <em>«Данные уже изменены другим пользователем. Откройте форму заново; Ваши изменения не записаны.»</em></li>
              <li><em>«Изменения не перезаписаны»</em>: <em>«Порядок или структура изменены другим пользователем. Закройте и снова откройте Порядок сортировки, чтобы получить актуальные строки.»</em></li>
              <li><em>«Нет доступа к данным»</em>: <em>«Не удаётся создать файл блокировки... Проверьте права на запись в папку данных и доступность сетевого ресурса.»</em></li>
              <li><em>«Конфликт сведений»</em>: <em>«Обнаружены разные сведения для одной записи с одинаковой версией. Данные сохранены в исходных файлах. Работа с записью остановлена: обратитесь к администратору...»</em></li>
              <li>Системное окно LibreOffice: <em>«Документ уже используется»</em> (при открытии старого лаунчера без <code>SuiteReleaseOwnLock</code> или прямом запуске файлов из <code>3in1-8_данные/</code>).</li>
            </ul>
          </div>
          <div class="card border-cyan">
            <div class="card-h text-cyan">Пошаговые действия при блокировке (шаги 1 → 4)</div>
            <ul class="ul-clean">
              <li><strong>Подождать 1–2 мин (таймаут 300 сек):</strong> при записи создаётся каталог <code>&lt;файл&gt;.lock</code> (10 попыток по 100 мс). Зависшая блокировка старше <strong>300 сек (5 минут)</strong> удаляется функцией <code>SuiteBreakStaleLock</code> автоматически.</li>
              <li><strong>Перезапуск без зависаний:</strong> закройте все окна LibreOffice и откройте актуальный ролевой файл — <code>SuiteReleaseOwnLock</code> сама удалит <code>.~lock.&lt;имя&gt;#</code>.</li>
              <li><strong>Сетевая папка / эскалация:</strong> при <em>«Нет доступа к данным»</em> проверьте доступ к <code>&lt;сетевая_папка&gt;</code>; при <em>«Конфликт сведений»</em> или блокировке дольше 5 мин — к администратору.</li>
            </ul>
          </div>
          <div class="callout call-mag">
            <div class="call-tag text-mag">ЕСЛИ ДАТУ ЗАСЕДАНИЯ СМЕНИЛИ ВО ВРЕМЯ РАБОТЫ</div>
            <p>Окно <em>«Дата изменена»</em>: <em>«Секретариат изменил дату заседания. Закройте программу и откройте снова; текущие данные не будут записаны на другую дату.»</em> — закройте модуль и откройте заново.</p>
          </div>
        </div>
        <div class="col-stack">
          <div class="card border-cyan" style="flex:1 1 auto;">
            <div class="card-h text-cyan">{ICON_MAIL} Ситуация 2: «Письмо не открылось»</div>
            <p class="p-sm"><strong>Различия Astra Linux (Evolution) и Windows + все ошибки:</strong></p>
            <ul class="ul-clean ul-lg">
              <li><strong>Astra Linux:</strong> ищет <code>/usr/bin/evolution</code>. Если не найден — <em>«Evolution не обнаружен в /usr/bin/evolution.»</em> При выборе Windows-варианта на Linux — <em>«Этот вариант предназначен для Windows. Выберите Evolution.»</em></li>
              <li><strong>Windows:</strong> выберите {btn("Почтовая программа Windows по умолчанию", "cyan")} (иначе <em>«Выберите почтовую программу Windows.»</em>; проверяется ветка реестра <code>mailto</code> / Outlook).</li>
              <li><strong>Предупреждение <em>«Полуавтомат»</em>:</strong> <em>«Для выбранного клиента автоматическая отправка не подтверждена. Открыть письмо для ручной проверки и отправки?»</em> — согласитесь на ручную проверку.</li>
              <li><strong>Ошибки адресатов и запуска:</strong> <em>«Исправьте основной email.»</em> / <em>«Исправьте резервный email.»</em> / <em>«Заполните email выбранного получателя или выключите запись из рассылки.»</em> / <em>«Не удалось подготовить письмо. Проверьте почтовый клиент и адреса. Ошибка: ...»</em></li>
              <li><strong>Успешная передача:</strong> <em>«Команда открытия письма передана. Проверьте его в почтовой программе; отправка и доставка ещё не подтверждены.»</em> — вложения сами не добавляются, отправку завершает пользователь.</li>
            </ul>
          </div>
          <div class="card border-lime">
            <div class="card-h text-lime">Диагностика рассылки за 4 шага и проверка «Журнала»</div>
            <div class="step-list">
              <div class="step-item"><span class="st-n text-lime">01</span><div>Проверьте клиент под вашу ОС ({btn("Evolution", "cyan")} или {btn("Почтовая программа Windows по умолчанию", "cyan")}) и режим {btn("Полуавтоматическое открытие", "lime")}.</div></div>
              <div class="step-item"><span class="st-n text-lime">02</span><div>В {btn("Общий справочник адресатов", "cyan")} проверьте формат <code>user@example.local</code> (с <code>@</code>, без пробелов/запятых/угловых скобок) и флажок {btn("Доступен для выбора", "lime")}.</div></div>
              <div class="step-item"><span class="st-n text-lime">03</span><div>Откройте Evolution / почтовик вручную, проверьте «Черновики» и «Исходящие» (вложения прикрепляются вручную).</div></div>
              <div class="step-item"><span class="st-n text-lime">04</span><div>Кнопки «Журнал» на экране нет — откройте файлы логов <code>Служебные_данные/mail_status.txt</code> и <code>mail_journal.tsv</code>.</div></div>
            </div>
          </div>
        </div>
      </div>
      {footer_bar(13)}
    </section>
    """)

    # SLIDE 14: Help Part 2 - File Not Created, System Errors & Support Template
    slides.append(f"""
    <section class="slide slide-last" id="slide-14">
      {header_bar("help", "ПОМОЩЬ · СИТУАЦИЯ 3 И ПОДДЕРЖКА", "Что делать, если «Не создался файл», системные сбои и заявка в поддержку", "lime")}
      <div class="body-grid cols-58-42">
        <div class="card border-lime card-fill">
          <div class="card-h text-lime">{ICON_WARN} Ситуация 3: все причины, почему «Не создался файл» или не сохранились данные</div>
          <table class="tbl tbl-relaxed" style="flex:1 1 auto;">
            <tr><th>Причина и модуль</th><th>Реальный текст ошибки (MsgBox) и точное действие</th></tr>
            <tr><td>Итоговый файл уже открыт и изменён (<code>absent</code>)</td><td><em>«Справка уже открыта»</em> → закройте файл отчёта в Writer без сохранения и повторите.</td></tr>
            <tr><td>Отменена перезапись файла (<code>absent</code>, <code>present</code>)</td><td>Диалоги <em>«Подтверждение замены»</em> / <em>«DOC»</em> → нажмите «Да» при повторном формировании.</td></tr>
            <tr><td>Нет прав записи / диск занят (<code>absent</code>, <code>present</code>)</td><td><em>«Не удалось сформировать DOCX»</em> / <em>«Ошибка DOC»</em> → проверьте права на <code>3in1-8_данные/&lt;модуль&gt;/</code> (<code>present</code> при ошибке прав сохраняет в <code>Work</code>/<code>Temp</code>).</td></tr>
            <tr><td>Не создана структура служб (<code>absent</code>)</td><td><em>«Сначала создайте структуру служб.»</em> → Составитель должен заполнить структуру.</td></tr>
            <tr><td>Никто не отмечен присутствующим (<code>present</code>)</td><td><em>«Отметьте хотя бы одного присутствующего участника.»</em> → отметьте личное участие или заместителя.</td></tr>
            <tr><td>Службы не подтверждены (<code>absent</code>, <code>present</code>, <code>povestka</code>)</td><td><em>«Не поданы сведения...»</em> / <em>«Не подтверждены службы — их участники пока не включены...»</em> → нажать {btn("Подтвердить правильность внесения данных", "lime")}.</td></tr>
            <tr><td>Пустой вопрос или недоступна <code>&lt;сетевая_папка&gt;</code> (<code>present</code>, <code>povestka</code>)</td><td><em>«Заполните текст вопроса для ...»</em> / <em>«Источник недоступен...»</em> → заполнить вопрос или обновить пути через {btn("Настройки исходных файлов…", "lime")}.</td></tr>
            <tr><td>Неполная карточка отсутствия / даты (<code>absent</code>)</td><td><em>«Заполните ФИО и должность замещающего.»</em> / <em>«Укажите причину отсутствия.»</em> / <em>«Дата окончания должна быть не раньше даты начала.»</em></td></tr>
            <tr><td>Не указан заместитель / гость (<code>present</code>, <code>povestka</code>)</td><td><em>«Укажите ФИО заместителя для ...»</em> / <em>«Заполните ФИО и организацию. Должность можно оставить пустой.»</em></td></tr>
            <tr><td>Конфликт замещений в Excel (<code>povestka</code>)</td><td><em>«В Excel есть конфликтующие замещения...»</em> → устраните противоречивые дубли по должности в исходном Excel.</td></tr>
            <tr><td>Не выбраны службы или неверный номер (все модули)</td><td><em>«Отметьте хотя бы одну службу.»</em> (в окне «Выбор служб») / <em>«Введите целый номер строки.»</em> (в «Порядок сортировки»).</td></tr>
          </table>
        </div>
        <div class="col-stack">
          <div class="card border-mag">
            <div class="card-h text-mag">Другие системные сбои (обработчики ошибок)</div>
            <ul class="ul-clean">
              <li><em>«Не определён пользователь»</em>: пусты <code>USERNAME</code>/<code>USER</code>/<code>LOGNAME</code> и отменён ручной ввод — откройте файл заново и введите логин.</li>
              <li><em>«Откройте основной ODT комплекса...»</em> / <em>«Основной файл перемещён...»</em>: запускайте только свой ролевой лаунчер рядом с <code>3in1-8_данные/</code>.</li>
              <li><em>«3in1 - причина ошибки»</em> / <em>«Не найдена рабочая папка 3in1-8_данные...»</em>: проверьте целостность распакованной папки и права доступа.</li>
              <li><em>«Изменения не подтверждены»</em>: при вопросе о выходе нажмите «Нет» и сохраните форму кнопкой подтверждения.</li>
            </ul>
          </div>
          <div class="card border-lime">
            <div class="card-h text-lime">{ICON_CHECK} Быстрый чек-лист перед обращением в поддержку</div>
            <ul class="ul-clean" style="margin-bottom:0;">
              <li>Включён уровень макросов {btn("Средний", "lime")}, закрыты лишние файлы отчётов (DOCX/DOC/ODT).</li>
              <li>Проверено, что файл открывался через свой ролевой лаунчер, а доступ к <code>&lt;сетевая_папка&gt;</code> активен.</li>
              <li>Сделан скриншот точного заголовка и текста окна ошибки (без закрытия до фиксации этапа).</li>
            </ul>
          </div>
          <div class="card border-cyan" style="flex:1 1 auto;">
            <div class="card-h text-cyan">Обращение в поддержку (обезличенный шаблон)</div>
            <p class="p-sm" style="color:#9AA8C7;margin-bottom:6px;">Прямые контакты поддержки в файлах проекта: <code>[уточнить]</code></p>
            <div class="tpl-box">
              <strong>Тема:</strong> Ошибка «3in1» (Отсутствующие / Присутствующие / Повестка)<br>
              <strong>Пользователь:</strong> Иванов И.И. (<code>user@example.local</code>)<br>
              <strong>Файл входа и ОС:</strong> <code>Registrator.odt</code> / <code>Sostavitel_*.odt</code>, Windows / Astra Linux<br>
              <strong>Папка данных:</strong> <code>&lt;сетевая_папка&gt;</code><br>
              <strong>Описание:</strong> точный текст окна ошибки и шаг перед сбоем<br>
              <strong>Обратная связь:</strong> <code>&lt;внутренний_телефон&gt;</code>
            </div>
          </div>
        </div>
      </div>
      {footer_bar(14)}
    </section>
    """)

    html_doc = f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<title>Комплекс «3in1» — Интерактивное руководство пользователя</title>
<style>
@page {{
  size: 1920px 1080px;
  margin: 0;
}}
* {{
  box-sizing: border-box;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}}
html, body {{
  margin: 0;
  padding: 0;
  background: #0B0F19;
  color: #EDF2FC;
  font-family: "Segoe UI", "DejaVu Sans", "Liberation Sans", Arial, sans-serif;
}}
code {{
  font-family: "Consolas", "DejaVu Sans Mono", monospace;
  font-size: 0.92em;
  background: #1B2540;
  color: #B8FF00;
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px solid #2A385C;
}}
.slide {{
  width: 1920px;
  height: 1080px;
  padding: 16px 26px 12px;
  position: relative;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  background: radial-gradient(circle at 85% 15%, #162240 0%, #0E1526 52%, #0B0F19 100%);
  page-break-after: always;
}}
.slide-last {{
  page-break-after: auto;
}}
.cover-glow-bar {{
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 6px;
  background: linear-gradient(90deg, #00F0FF 0%, #FF2A85 50%, #B8FF00 100%);
}}
.top-bar {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1.5px solid #253356;
  padding-bottom: 9px;
  margin-bottom: 10px;
  flex-shrink: 0;
}}
.brand-wrap {{
  display: flex;
  align-items: center;
  gap: 16px;
}}
.brand-pill {{
  display: inline-block;
  text-decoration: none;
  background: #00F0FF;
  color: #0B0F19;
  font-weight: 800;
  font-size: 20px;
  padding: 6px 14px;
  border-radius: 8px;
  letter-spacing: 0.5px;
}}
.crumb {{
  display: flex;
  align-items: center;
  gap: 12px;
}}
.slide-h1 {{
  font-size: 25px;
  font-weight: 700;
  color: #EDF2FC;
}}
.top-nav {{
  display: flex;
  gap: 8px;
}}
.nav-link {{
  text-decoration: none;
  color: #9AA8C7;
  background: #141B2D;
  border: 1.5px solid #283659;
  padding: 7px 14px;
  border-radius: 8px;
  font-size: 15px;
  font-weight: 600;
}}
.nav-active {{
  color: #0B0F19;
  background: #00F0FF;
  border-color: #00F0FF;
}}
.badge-sec {{
  display: inline-block;
  font-size: 13px;
  font-weight: 800;
  padding: 4px 11px;
  border-radius: 6px;
  letter-spacing: 0.6px;
  text-transform: uppercase;
}}
.badge-cyan {{ background: rgba(0,240,255,0.14); color: #00F0FF; border: 1.5px solid #00F0FF; }}
.badge-mag {{ background: rgba(255,42,133,0.14); color: #FF2A85; border: 1.5px solid #FF2A85; }}
.badge-lime {{ background: rgba(184,255,0,0.14); color: #B8FF00; border: 1.5px solid #B8FF00; }}
.text-cyan {{ color: #00F0FF; }}
.text-mag {{ color: #FF2A85; }}
.text-lime {{ color: #B8FF00; }}
.border-cyan {{ border-color: #00F0FF !important; box-shadow: 0 0 18px rgba(0,240,255,0.10); }}
.border-mag {{ border-color: #FF2A85 !important; box-shadow: 0 0 18px rgba(255,42,133,0.10); }}
.border-lime {{ border-color: #B8FF00 !important; box-shadow: 0 0 18px rgba(184,255,0,0.10); }}

/* Cover layout */
.cover-main {{
  display: grid;
  grid-template-columns: 1.05fr 0.95fr;
  gap: 38px;
  align-items: center;
  flex: 1;
}}
.pill-row {{ display: flex; gap: 10px; margin-bottom: 22px; }}
.cover-title {{
  font-size: 62px;
  line-height: 1.1;
  margin: 0 0 22px;
  font-weight: 800;
}}
.cover-lead {{
  font-size: 23px;
  line-height: 1.45;
  color: #9AA8C7;
  margin: 0 0 30px;
}}
.cover-actions {{
  display: flex;
  gap: 14px;
  margin-bottom: 28px;
}}
.cta-btn {{
  text-decoration: none;
  font-size: 19px;
  font-weight: 700;
  padding: 14px 24px;
  border-radius: 10px;
}}
.cta-cyan {{ background: #00F0FF; color: #0B0F19; }}
.cta-mag {{ background: rgba(255,42,133,0.16); color: #FF2A85; border: 1.5px solid #FF2A85; }}
.cta-outline {{ background: #141B2D; color: #EDF2FC; border: 1.5px solid #354772; }}
.cover-note {{
  background: #141B2D;
  border: 1.5px solid #283659;
  border-radius: 12px;
  padding: 16px 20px;
  font-size: 17px;
  line-height: 1.45;
  color: #CBD6EE;
}}
.cover-right {{
  display: grid;
  gap: 16px;
}}
.role-card {{
  display: block;
  text-decoration: none;
  background: #141B2D;
  border: 1.5px solid #283659;
  border-radius: 14px;
  padding: 18px 22px;
}}
.rc-top {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}}
.step-num {{
  font-size: 26px;
  font-weight: 800;
}}
.rc-title {{
  font-size: 22px;
  font-weight: 700;
  color: #EDF2FC;
  margin-bottom: 6px;
}}
.rc-desc {{
  font-size: 16px;
  color: #9AA8C7;
  line-height: 1.38;
}}

/* Body Grids */
.body-grid {{
  flex: 1;
  display: grid;
  gap: 16px;
  min-height: 0;
  align-items: stretch;
}}
.cols-62-38 {{ grid-template-columns: 1.48fr 1fr; }}
.cols-52-48 {{ grid-template-columns: 1.08fr 0.92fr; }}
.cols-48-52 {{ grid-template-columns: 0.95fr 1.05fr; }}
.cols-58-42 {{ grid-template-columns: 1.24fr 0.96fr; }}
.cols-50-50 {{ grid-template-columns: 1fr 1fr; }}
.cols-shot-right {{ grid-template-columns: 0.78fr 1.22fr; }}
.cols-shot-right-balanced {{ grid-template-columns: 0.84fr 1.16fr; }}
.cols-shot-left {{ grid-template-columns: 1.22fr 0.78fr; }}

.col-stack {{
  display: flex;
  flex-direction: column;
  gap: 12px;
  min-height: 0;
  height: 100%;
}}
.card {{
  background: #141B2D;
  border: 1.5px solid #2A385C;
  border-radius: 14px;
  padding: 14px 18px;
}}
.card-fill {{
  display: flex;
  flex-direction: column;
  min-height: 0;
}}
.card-h {{
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 18.5px;
  font-weight: 700;
  margin-bottom: 9px;
}}
.p-sm {{
  font-size: 15.5px;
  line-height: 1.38;
  margin: 0 0 8px;
  color: #DCE5F7;
}}

/* Steps */
.step-list {{
  display: grid;
  gap: 8px;
}}
.step-spacious {{
  gap: 12px;
}}
.step-item {{
  display: grid;
  grid-template-columns: 40px 1fr;
  gap: 10px;
  align-items: start;
  font-size: 15.5px;
  line-height: 1.36;
  color: #E5ECFA;
  background: #0F1525;
  border: 1px solid #222F4D;
  border-radius: 10px;
  padding: 8px 11px;
}}
.step-spacious .step-item {{
  font-size: 16.5px;
  padding: 11px 13px;
}}
.st-n {{
  font-size: 20px;
  font-weight: 800;
  line-height: 1.15;
}}

/* UI Button chips */
.ui-btn {{
  display: inline-block;
  font-weight: 700;
  padding: 0 6px;
  border-radius: 5px;
  font-size: 0.95em;
}}
.ui-cyan {{ background: rgba(0,240,255,0.14); color: #7AF6FF; border: 1px solid rgba(0,240,255,0.55); }}
.ui-mag {{ background: rgba(255,42,133,0.16); color: #FF82B8; border: 1px solid rgba(255,42,133,0.65); }}
.ui-lime {{ background: rgba(184,255,0,0.14); color: #D4FF66; border: 1px solid rgba(184,255,0,0.55); }}

/* TOC */
.toc-grid {{
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}}
.toc-stretch {{
  flex: 1;
  grid-template-rows: repeat(7, 1fr);
  gap: 12px;
}}
.toc-row {{
  display: grid;
  grid-template-columns: 38px 1fr 66px;
  align-items: center;
  gap: 10px;
  text-decoration: none;
  background: #0F1525;
  border: 1.5px solid #273556;
  border-radius: 10px;
  padding: 10px 14px;
}}
.toc-num {{ font-size: 21px; font-weight: 800; }}
.toc-txt {{ font-size: 16.8px; font-weight: 600; color: #EDF2FC; line-height: 1.25; }}
.toc-pg {{
  text-align: right;
  font-size: 14px;
  font-weight: 700;
  color: #9AA8C7;
  background: #18223A;
  padding: 4px 8px;
  border-radius: 6px;
}}

/* Tables & Lists */
.tbl {{
  width: 100%;
  border-collapse: collapse;
  font-size: 14.5px;
  line-height: 1.3;
}}
.tbl-lg {{
  font-size: 15.8px;
  line-height: 1.36;
}}
.tbl-dense {{
  font-size: 13.8px;
  line-height: 1.25;
}}
.tbl th {{
  text-align: left;
  color: #9AA8C7;
  font-weight: 700;
  border-bottom: 1.5px solid #2B3A60;
  padding: 5px 8px;
}}
.tbl td {{
  border-bottom: 1px solid #202C49;
  padding: 5px 8px;
  vertical-align: top;
  color: #E2EAF9;
}}
.tbl-dense th, .tbl-dense td {{
  padding: 4.5px 7px;
}}
.tbl-relaxed {{
  font-size: 14.8px;
  line-height: 1.34;
}}
.tbl-relaxed th, .tbl-relaxed td {{
  padding: 8px 9px;
}}
.ul-clean {{
  margin: 0;
  padding-left: 19px;
  font-size: 15px;
  line-height: 1.36;
  color: #DCE5F7;
}}
.ul-lg {{
  font-size: 16.5px;
  line-height: 1.44;
}}
.ul-clean li {{ margin-bottom: 5px; }}
.ul-lg li {{ margin-bottom: 9px; }}

/* Callouts */
.callout {{
  background: #11192E;
  border-radius: 12px;
  padding: 10px 14px;
  border-left: 5px solid #00F0FF;
  border-top: 1px solid #253356;
  border-right: 1px solid #253356;
  border-bottom: 1px solid #253356;
}}
.call-cyan {{ border-left-color: #00F0FF; }}
.call-mag {{ border-left-color: #FF2A85; }}
.call-lime {{ border-left-color: #B8FF00; }}
.call-tag {{ font-size: 13px; font-weight: 800; letter-spacing: 0.7px; margin-bottom: 3px; }}
.callout p {{ margin: 0; font-size: 15px; line-height: 1.34; color: #DCE5F7; }}

/* Screenshot placeholders & filled */
.shot-box {{
  background: #101729;
  border-radius: 14px;
  padding: 12px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  min-height: 0;
}}
.shot-placeholder {{
  border: 2px dashed #00F0FF;
}}
.shot-filled {{
  border: 1.5px solid #00F0FF;
  padding: 6px 8px 5px;
  justify-content: space-between;
  overflow: hidden;
}}
.shot-filled img {{
  flex: 1 1 0;
  min-height: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
  border-radius: 6px;
  display: block;
}}
.shot-cap {{
  flex-shrink: 0;
  font-size: 13.5px;
  color: #9AA8C7;
  margin-top: 4px;
  line-height: 1.2;
}}
.shot-icon {{ margin-bottom: 8px; opacity: 0.9; }}
.shot-title {{ font-size: 18px; font-weight: 700; color: #EDF2FC; margin-bottom: 6px; }}
.shot-meta {{ font-size: 14px; color: #9AA8C7; }}

.mini-links {{
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px;
}}
.mini-btn {{
  display: block;
  text-align: center;
  text-decoration: none;
  background: #0F1525;
  border: 1.5px solid #2A385C;
  border-radius: 9px;
  padding: 10px 8px;
  font-size: 14px;
  font-weight: 700;
}}
.tpl-box {{
  background: #0B101D;
  border: 1px solid #2B3B61;
  border-radius: 8px;
  padding: 10px 14px;
  font-size: 14.5px;
  line-height: 1.45;
  color: #DCE5F7;
}}

/* Footer */
.foot-bar {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-top: 1px solid #202D4B;
  padding-top: 7px;
  margin-top: 8px;
  flex-shrink: 0;
}}
.foot-left {{ font-size: 14px; color: #7C8BB0; }}
.foot-right {{ display: flex; align-items: center; gap: 10px; }}
.foot-btn {{
  text-decoration: none;
  background: #141B2D;
  border: 1.5px solid #2C3C63;
  color: #EDF2FC;
  font-size: 14px;
  font-weight: 700;
  padding: 5px 14px;
  border-radius: 7px;
}}
.foot-btn.disabled {{ opacity: 0.35; }}
.page-pill {{
  font-size: 14px;
  font-weight: 800;
  color: #00F0FF;
  background: #111A30;
  border: 1px solid #00F0FF;
  padding: 5px 12px;
  border-radius: 7px;
}}
</style>
</head>
<body>
{"".join(slides)}
</body>
</html>
"""
    return html_doc


def find_browser() -> str:
    for p in EDGE_PATHS:
        if os.path.exists(p):
            return p
    raise FileNotFoundError("Microsoft Edge or Chrome executable not found")


def render_pdf_with_edge():
    exe = find_browser()
    file_uri = HTML_PATH.resolve().as_uri()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=exe,
            headless=True,
            args=["--disable-gpu", "--no-sandbox"],
        )
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.goto(file_uri, wait_until="load")
        page.emulate_media(media="print")
        page.pdf(
            path=str(TMP_PDF_PATH),
            width="1920px",
            height="1080px",
            print_background=True,
            prefer_css_page_size=True,
            margin={"top": "0px", "right": "0px", "bottom": "0px", "left": "0px"},
        )
        browser.close()


def postprocess_pdf():
    doc = fitz.open(str(TMP_PDF_PATH))
    toc = [
        [1, "1. Общая информация и запуск «3in1»", 1],
        [2, "Слайд 1 · Обложка и навигация по модулям", 1],
        [2, "Слайд 2 · Оглавление и карта ролевых файлов", 2],
        [2, "Слайд 3 · Первый запуск, макросы «Средний», Windows / Astra Linux", 3],
        [2, "Слайд 4 · Окно выбора «3in1» и правильное закрытие", 4],
        [1, "2. Модуль «Отсутствующие»", 5],
        [2, "Слайд 5 · Регистратор: выбор служб, периоды и подтверждение", 5],
        [2, "Слайд 6 · Составитель: структура, сортировка, DOCX и ошибки", 6],
        [2, "Слайд 7 · Общий справочник адресатов и рассылка писем", 7],
        [1, "3. Модуль «Присутствующие»", 8],
        [2, "Слайд 8 · Секретариат: дата, № протокола, внешние, DOC", 8],
        [2, "Слайд 9 · Подразделения: участие, вопросы и ошибки", 9],
        [1, "4. Модуль «Повестка» (ОРПСР)", 10],
        [2, "Слайд 10 · Назначение, роли, дата ПО и 4 исходных файла", 10],
        [2, "Слайд 11 · Ввод подразделений, сортировка и правило 0–3 дней", 11],
        [2, "Слайд 12 · Формирование повестки .odt и ошибки", 12],
        [1, "5. Общая памятка «Что делать, если…»", 13],
        [2, "Слайд 13 · Ситуации: «Программа занята» и «Письмо не открылось»", 13],
        [2, "Слайд 14 · «Не создался файл», сбои и заявка в поддержку", 14],
    ]
    doc.set_toc(toc)
    doc.set_metadata({
        "title": "Комплекс 3in1 — Интерактивная инструкция пользователя",
        "subject": "Отсутствующие / Присутствующие (Секретариат) / Повестка (ОРПСР)",
        "author": "3in1 Documentation",
        "creator": "build_guide.py (Playwright + Edge + PyMuPDF)",
    })
    doc.save(str(PDF_PATH), garbage=3, deflate=True)
    doc.close()
    if TMP_PDF_PATH.exists():
        TMP_PDF_PATH.unlink()


def verify_and_render_previews():
    doc = fitz.open(str(PDF_PATH))
    page_count = len(doc)
    assert page_count == 14, f"Expected 14 pages, got {page_count}"

    # Verify page size 16:9
    for idx, page in enumerate(doc, 1):
        r = page.rect
        ratio = r.width / r.height
        assert abs(ratio - 16 / 9) < 0.02, f"Page {idx} is not 16:9: {r.width}x{r.height}"

    # Verify TOC bookmarks
    toc = doc.get_toc()
    assert len(toc) >= 14, f"Expected >= 14 TOC items, got {len(toc)}"
    for lvl, title, pg in toc:
        assert 1 <= pg <= 14, f"Invalid TOC page {pg} for {title}"

    # Verify interactive internal links
    total_links = 0
    per_page_links = []
    full_text = []
    for idx, page in enumerate(doc):
        links = page.get_links()
        per_page_links.append(len(links))
        for lk in links:
            assert lk.get("kind") in (fitz.LINK_GOTO, fitz.LINK_NAMED), f"Unexpected link kind on page {idx+1}: {lk}"
            dest_pg = lk.get("page", -1)
            assert 0 <= dest_pg < 14, f"Broken link target {dest_pg} on page {idx+1}"
        total_links += len(links)
        full_text.append(page.get_text("text"))

    assert total_links > 0, "No interactive PDF links found!"

    # Audit anonymization across extracted PDF text
    joined = "\n".join(full_text)
    at_hits = re.findall(r"\S*@\S*", joined)
    bad_at = [x for x in at_hits if "example.local" not in x and x != "@"]
    bad_ips = re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", joined)
    bad_domains = re.findall(r"(?:balnps|rosenergoatom|\\\\[A-Za-z0-9_.-]+|Общестанционные)", joined, re.I)
    assert not bad_at, f"Forbidden @ found: {bad_at}"
    assert not bad_ips, f"Forbidden IP found: {bad_ips}"
    assert not bad_domains, f"Forbidden domain/UNC found: {bad_domains}"

    # Render PNG previews for visual verification
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for idx, page in enumerate(doc, 1):
        pix = page.get_pixmap(matrix=fitz.Matrix(0.65, 0.65), alpha=False)
        pix.save(str(PREVIEW_DIR / f"slide_{idx:02d}.png"))

    doc.close()
    print(f"PDF VERIFIED OK: {PDF_PATH}")
    print(f"  Pages: {page_count} (16:9) | Size: {PDF_PATH.stat().st_size:,} B")
    print(f"  Outline (Bookmarks): {len(toc)} entries")
    print(f"  Interactive GOTO links: {total_links} total -> per page: {per_page_links}")
    print(f"  Anonymization check: 0 leaks (at_hits={len(at_hits)})")
    print(f"  Previews rendered to: {PREVIEW_DIR}")


def main():
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    html_text = build_slides_html()
    HTML_PATH.write_text(html_text, encoding="utf-8", newline="\n")
    print(f"HTML generated: {HTML_PATH} ({HTML_PATH.stat().st_size:,} B)")
    render_pdf_with_edge()
    postprocess_pdf()
    verify_and_render_previews()


if __name__ == "__main__":
    main()

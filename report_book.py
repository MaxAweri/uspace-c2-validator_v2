"""Збірник до восьми контрольних прикладів U-space C2 Validator, додаток Б."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from zipfile import ZipFile

from pypdf import PdfReader, PdfWriter
from pypdf.annotations import Link
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from packet_diagnostics import diagnostic_rows


# Коментарі та номери сторінок відповідають саме опублікованим восьми наборам.
ARCHIVE_SHA256 = "68e22b8d78e71d328e9755c7b5f73d021dc40301db4f217c62e21c44fddae9a0"
BLUE, LIGHT, INK = "#385D8A", "#DBE5F1", "#142436"
LEFT, RIGHT = 43, 552
WIDTH = RIGHT - LEFT
TITLE = "Звіти з коментарями"
CASES = (
    (
        "Скільки часу станція чекала на оновлення?",
        "Між оновленнями минуло 4 с за допустимої паузи 1 с.",
        "За 120 с станція отримала весь потік із 301 повідомлення. У семи з них додаткова затримка "
        "перевищила 1000 мс. Найбільше затрималося повідомлення № 100, яке борт "
        "зареєстрував на 40-й секунді. Його додаткова затримка становила 3600 мс.",
        "Якщо під час огляду фасаду пілот стежить за положенням борту за координатами, "
        "перевірте, чи припала пауза на цей маневр.",
        8,
    ),
    (
        "Як пауза вплинула на затримку під час маневру?",
        "За весь сеанс L₉₅ становив 1 мс, під час маневру – 2622,45 мс.",
        "Усі сім перевищень припали на вибраний інтервал. Це 14 % від 50 повідомлень "
        "за час маневру і лише 2,33 % від 301 повідомлення за весь сеанс.",
        "За записом маршруту перевірте, чи збігаються початок і кінець вибраного "
        "інтервалу з часом виконання маневру.",
        5,
    ),
    (
        "Як вибір базового рівня впливає на результат?",
        "Для тих самих 50 повідомлень L₉₅ становив 1 або 1200 мс.",
        "Усі 50 повідомлень надійшли на 1200 мс пізніше. Якщо обчислити базовий "
        "рівень за цими самими повідомленнями, після його віднімання сталий приріст зникає.",
        "Щоб виявити таке збільшення затримки, використайте базовий рівень попереднього "
        "інтервалу, переконавшись, що зсув годинників і спосіб реєстрації подій не змінилися.",
        5,
    ),
    (
        "Що сталося, коли затримались 15 повідомлень поспіль?",
        "Найдовша пауза між прийманнями становила 3,4 с.",
        "Для останніх 15 повідомлень, починаючи з № 286, час приймання зміщено на 3 с. "
        "Замість звичайних для цього потоку 0,4 с станція чекала на повідомлення № 286 3,4 с.",
        "Якщо пілоту потрібні оновлення щосекунди, пауза перевищує допустиму тривалість на 2,4 с.",
        5,
    ),
    (
        "Як змінилася пауза за 15 поодиноких затримок?",
        "Найдовша пауза між прийманнями скоротилася до 0,8 с.",
        "Між затриманими повідомленнями станція отримувала інші оновлення. Як і у звіті 04, "
        "значення L₉₉ та максимальної додаткової затримки збіглися й становили 3000 мс.",
        "Якщо дозволена пауза становить 1 с, вимогу виконано. Щоб оцінити актуальність "
        "координат, перевірте також, у якій послідовності надходили повідомлення.",
        5,
    ),
    (
        "Для скількох команд відомий час виконання?",
        "Для трьох із чотирьох. Бракує мітки виконання M3.",
        "Для третьої команди зміни режиму (M3) відомий лише час надсилання. Найбільше "
        "з трьох виміряних значень, 340 мс, стосується однієї з інших команд.",
        "Для розрахунку потрібна бортова мітка зміни режиму за командою M3, "
        "узгоджена за часом із міткою надсилання.",
        13,
    ),
    (
        "Чи виконано команду M3 за 600 мс?",
        "За результатом 605 ± 20 мс однозначної відповіді немає.",
        "З урахуванням похибки узгодження годинників команда могла виконуватися від 585 "
        "до 625 мс. Межа 600 мс проходить усередині цього діапазону.",
        "Для перевірки межі 600 мс потрібне точніше узгодження годинників. Якщо для "
        "операції обґрунтовано межу 900 мс, навіть найбільше можливе значення її не перевищує.",
        13,
    ),
    (
        "Коли на пульті з’явилося попередження?",
        "У записі немає мітки появи попередження.",
        "Для телеметрії L₉₅ становить 20 мс. За часом приймання повідомлення на станції "
        "неможливо визначити момент появи попередження на екрані пульта.",
        "Щоб виміряти час до появи попередження, потрібні мітки події, яка його викликала, "
        "і появи індикації на пульті, приведені до спільної часової шкали.",
        1,
    ),
)


def register_fonts():
    for folder, regular, bold in (
        ("C:/Windows/Fonts", "calibri.ttf", "calibrib.ttf"),
        ("C:/Windows/Fonts", "arial.ttf", "arialbd.ttf"),
        ("/usr/share/fonts/truetype/dejavu", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
        ("/System/Library/Fonts/Supplemental", "Arial.ttf", "Arial Bold.ttf"),
    ):
        if all((Path(folder) / f).is_file() for f in (regular, bold)):
            pdfmetrics.registerFont(TTFont("Body", str(Path(folder) / regular)))
            pdfmetrics.registerFont(TTFont("Heading", str(Path(folder) / bold)))
            return
    raise FileNotFoundError("Calibri / Arial / DejaVu Sans")


class Sheet:
    """Додаткові сторінки збірника. Координати посилань відповідають висоті тексту."""

    def __init__(self, title, section, page, version):
        self.buffer = BytesIO()
        self.canvas = Canvas(self.buffer, pagesize=(595, 842), invariant=True)
        self.links = []
        self.line(LEFT, 810, "U-space C2 Validator", 10, "Heading", BLUE)
        self.line(RIGHT, 810, section, 10, right=True)
        self.canvas.setStrokeColor(BLUE)
        for y in (800, 48):
            self.canvas.line(LEFT, y, RIGHT, y)
        self.line(LEFT, 29, f"Версія програмного забезпечення {version}", 9)
        self.line(RIGHT, 29, f"Сторінка {page + 1}", 10, right=True)
        if page:
            self.line(251, 29, "До покажчика", 10, "Heading", BLUE)
            self.links.append(((241, 20, 353, 44), 0))
        self.y = 782
        self.paragraph(title, 16, "Heading", "#24476A", 12)

    def line(self, x, y, value, size=11, font="Body", color=INK, right=False):
        self.canvas.setFont(font, size)
        self.canvas.setFillColor(color)
        draw = self.canvas.drawRightString if right else self.canvas.drawString
        draw(x, y, value)

    def paragraph(self, value, size=11, font="Body", color=INK, after=10):
        for item in simpleSplit(value, font, size, WIDTH):
            self.line(LEFT, self.y-size, item, size, font, color)
            self.y -= size * 1.3
        self.y -= after

    def row(self, values, widths, *, header=False, targets=None, question=False, numeric=False):
        if sum(widths) != WIDTH:
            raise ValueError("Ширина таблиці не відповідає ширині сторінки")
        cells = []
        for i, (value, width) in enumerate(zip(values, widths, strict=True)):
            lines = []
            for n, part in enumerate(value.split("\n")):
                font = "Heading" if header or (question and i == 1 and n == 0) else "Body"
                lines.extend((s, font) for s in simpleSplit(part, font, 11, width-12))
            cells.append(lines)
        leading = 14
        padding = 5 if question or header else 4
        height = max(map(len, cells)) * leading + 2 * padding
        top = self.y
        self.y -= height
        if self.y < 54:
            raise ValueError("Таблиця виходить за межі сторінки")
        x = LEFT
        for i, (lines, width) in enumerate(zip(cells, widths)):
            dest = targets[i] if targets else None
            fill = BLUE if header else LIGHT if i == 0 else "#FFFFFF"
            self.canvas.setStrokeColor(BLUE if header else "#8494A6")
            self.canvas.setLineWidth(0.4)
            self.canvas.setFillColor(fill)
            self.canvas.rect(x, self.y, width, height, fill=1)
            y = self.y + (height + len(lines)*leading)/2 - 10.5
            for s, font in lines:
                center = numeric or width <= 90
                left = x + ((width - pdfmetrics.stringWidth(s, font, 11))/2 if center else 6)
                color = "#FFFFFF" if header else BLUE if dest is not None and center else INK
                self.line(left, y, s, 11, font, color)
                y -= leading
            if dest is not None:
                self.links.append(((x, self.y, x+width, top), dest))
            x += width

    def finish(self, writer):
        if self.y < 49:
            raise ValueError("Текст перекриває нижній колонтитул")
        self.canvas.save()
        writer.add_page(PdfReader(self.buffer).pages[0])
        return self.links


def index_page(writer, starts, version):
    sheet = Sheet(TITLE, "Контрольні приклади", 0, version)
    sheet.paragraph("Виберіть запитання, щоб відкрити коментар, або натисніть номер сторінки "
                    "у стовпці «Розрахунок», щоб одразу переглянути дані звіту.", 12, after=16)
    sheet.row(["Порівняння результатів для різних завдань оператора", "с. 2"],
              [431, 78], header=True, targets=[1, 1])
    sheet.y -= 14
    widths = [42, 313, 76, 78]
    sheet.row(["Звіт", "Запитання та результат", "Коментар", "Розрахунок"], widths, header=True)
    for i, (case, start) in enumerate(zip(CASES, starts, strict=True)):
        target = start + case[4]
        sheet.row([f"{i+1:02}", case[0] + "\n" + case[1], f"с. {start+1}", f"с. {target+1}"],
                  widths, question=True, targets=[start, start, start, target])
    sheet.y -= 14
    sheet.paragraph("Усі приклади побудовано на синтетичних записах. Наприкінці кожного звіту пояснено скорочення. У покажчику наведено "
                    "сторінки збірника, а в додатку Б до роботи – сторінки окремих звітів.", 10)
    return sheet.finish(writer)


def comparison_page(writer, results, version):
    sheet = Sheet("Що можна з’ясувати за записом зв’язку", "Порівняння результатів", 1, version)
    widths = [129, 380]
    sheet.row(["Звіти", "Що перевірити для своєї місії"], widths, header=True)
    for label, description in [
        ("01 і 02. Огляд фасаду", "Станція отримала всі повідомлення, хоча під час маневру "
         "оновлень не було 4 секунди. Зіставте цей інтервал із допустимою для маневру паузою."),
        ("03. Ділянка маршруту", "Щоб виявити стале збільшення затримки, порівняйте мітки за "
         "однакового базового рівня. Переконайтеся, що зсув годинників не змінився."),
        ("04 і 05. Оновлення координат", "За однакових L₉₅, L₉₉ та найбільшої затримки "
         "паузи між оновленнями сягали 3,4 с або 0,8 с. Перевірте, чи затримувалися "
         "повідомлення поспіль."),
        ("06 і 07. Зміна режиму", "Для команди M3 в одному записі бракує мітки виконання, "
         "в іншому точності часу недостатньо, щоб перевірити дотримання межі 600 мс."),
        ("08. Індикація на пульті", "Щоб з’ясувати, коли на екрані з’явилося попередження, "
         "потрібен запис індикації на пульті. Телеметрія підтверджує лише приймання повідомлень."),
    ]:
        sheet.row([label, description], widths)
    sheet.y -= 20
    sheet.paragraph("Додаткова затримка та найдовша пауза за весь сеанс", 13, "Heading", BLUE)
    widths = [55, 78, 78, 150, 148]
    sheet.row(["Звіт", "L₉₅, мс", "L₉₉, мс", "Найбільша додаткова\nзатримка, мс",
               "Найдовша пауза між\nприйманнями, с"], widths, header=True, numeric=True)
    for i, report in enumerate(results, 1):
        events = report["excess_delay_events"]
        values = [events[key] for key in ("l_p95_ms", "l_p99_ms", "max_delay_ms")]
        values.append(report["max_reception_gap_s"])
        sheet.row([f"{i:02}"] + [f"{v:g}".replace(".", ",") for v in values], widths, numeric=True)
    sheet.y -= 12
    sheet.paragraph("L₉₅ та L₉₉ характеризують додаткову затримку для 95 % та 99 % повідомлень. "
                    "Тривалість паузи визначено за часом двох послідовних приймань на станції.", 10)
    return sheet.finish(writer)


def comment_page(writer, i, start, report):
    question, answer, details, action, target = CASES[i]
    sheet = Sheet(question, f"Звіт {i+1:02}   /   Коментар", start, report["tool_version"])
    sheet.row([answer], [WIDTH], header=True)
    sheet.row(["На що звернути увагу", details], [130, 379])
    sheet.row(["Висновок для оператора", action], [130, 379])
    sheet.y -= 18
    sheet.row(["Відкрити звіт", f"Перейти до розрахунку у звіті {i+1:02}  /  с. {target}"],
              [130, 379], header=True, targets=[start+1, start+target])
    sheet.y -= 22
    sheet.row(["Додаткова затримка за весь сеанс", "Значення"], [260, 249], header=True)
    for pair in diagnostic_rows(report["excess_delay_events"], report["max_reception_gap_s"], True):
        sheet.row(pair, [260, 249])
    return sheet.finish(writer)


def build_book(archive, output):
    if Path(archive).resolve() == Path(output).resolve():
        raise ValueError("Для збірника вкажіть окремий файл PDF.")
    raw = Path(archive).read_bytes()
    if sha256(raw).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Коментарі стосуються архіву C2_reports.zip із джерела [46]. "
                         "Перевірте версію та контрольну суму архіву.")
    writer = PdfWriter()
    reports, results, starts = [], [], []
    pos = 2
    with ZipFile(BytesIO(raw)) as data:
        for i in range(1, len(CASES)+1):
            names = [key for key in data.namelist() if key.startswith(f"{i:02}/")]
            report = PdfReader(BytesIO(data.read(next(key for key in names if key.endswith(".pdf")))))
            results.append(json.loads(data.read(next(key for key in names if key.endswith(".report.json")))))
            reports.append(report)
            starts.append(pos)
            pos += len(report.pages) + 1

    register_fonts()
    version = results[0]["tool_version"]
    links = {0: index_page(writer, starts, version), 1: comparison_page(writer, results, version)}
    writer.add_outline_item("Покажчик", 0)
    writer.add_outline_item("Порівняння", 1)
    for i, (report, start) in enumerate(zip(reports, starts, strict=True)):
        links[start] = comment_page(writer, i, start, results[i])
        writer.append(report, import_outline=False)
        parent = writer.add_outline_item(f"{i+1:02}. {CASES[i][0]}", start)
        writer.add_outline_item("Звіт оператора", start+1, parent=parent)
        writer.add_outline_item("Розрахунок", start+CASES[i][4], parent=parent)

    for source, regions in links.items():
        for rect, dest in regions:
            writer.add_annotation(source, Link(rect=rect, target_page_index=dest))
    writer.add_metadata({"/Title": TITLE, "/Author": "Максим Садовський"})
    writer.write(str(output))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="C2_reports.zip")
    parser.add_argument("output", type=Path, nargs="?", default=Path("Звіти_з_коментарями.pdf"))
    args = parser.parse_args()
    build_book(args.archive, args.output)

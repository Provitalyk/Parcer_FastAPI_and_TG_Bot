from fastapi import FastAPI, Request, Query
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.templating import Jinja2Templates
from utils import get_news
import os
import pdfkit
from jinja2 import Template

web_app = FastAPI(title="Парсер новостей")

templates = Jinja2Templates(directory="templates")

# Папка для PDF
PDF_DIR = "pdfs"
os.makedirs(PDF_DIR, exist_ok=True)

# Путь к wkhtmltopdf
WKHTMLTOPDF_PATH = r"D:\wkhtmltopdf\bin\wkhtmltopdf.exe"
config = pdfkit.configuration(wkhtmltopdf=WKHTMLTOPDF_PATH)


# Определяем SOURCES как глобальную переменную
SOURCES = {
    "gnews": "GNews",
    "habr": "Habr",
    "lenta": "Lenta.ru",
    "rbk": "РБК"
}


@web_app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request, "sources": SOURCES})


@web_app.get("/search", response_class=HTMLResponse)
async def search(request: Request, q: str, source: str = "gnews"):
    articles = get_news(q, source=source, max_articles=10)
    return templates.TemplateResponse("index.html", {
        "request": request,
        "query": q,
        "articles": articles,
        "source": source,
        "sources": SOURCES
    })


@web_app.get("/pdf")
async def generate_pdf(q: str = Query(...)):
    articles = get_news(q, max_articles=10)

    if not articles:
        return {"error": "Нет новостей для сохранения"}

    # HTML шаблон для PDF
    html_template = """
    <h1>Новости по запросу: {{ query }}</h1>
    <p><i>Сгенерировано через парсер новостей</i></p>
    <hr>
    {% for article in articles %}
    <h2>{{ article.title }}</h2>
    <p><b>Дата:</b> {{ article.publishedAt }}</p>
    <p><i>{{ article.description }}</i></p>
    <p><a href="{{ article.url }}">Читать оригинал</a></p>
    <hr>
    {% endfor %}
    """

    template = Template(html_template)
    html_content = template.render(query=q, articles=articles)

    # Генерируем PDF
    pdf_file = os.path.join(PDF_DIR, f"news_{q}.pdf")

    try:
        pdfkit.from_string(html_content, pdf_file, configuration=config, options={
            "enable-local-file-access": "",
            "encoding": "UTF-8",
            "no-stop-slow-scripts": "",
            "javascript-delay": "5000"
        })
    except Exception as e:
        print(f"Ошибка генерации PDF: {e}")
        return {"error": "Не удалось сгенерировать PDF"}

    return FileResponse(
        path=pdf_file,
        filename=f"news_{q}.pdf",
        media_type="application/pdf"
    )
import os
import re
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup
import pandas as pd

URL_BASE = "https://isoto-mondragon.github.io/puzztime-resenas"
datos = []


sesion = requests.Session()
reintentos = Retry(total=5, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504])
sesion.mount("https://", HTTPAdapter(max_retries=reintentos))


def obtener_soup(url):
    try:
        resp = sesion.get(url, timeout=15)
        resp.raise_for_status()
        return BeautifulSoup(resp.content, "html.parser")
    except requests.exceptions.RequestException as e:
        print(f"Error de red en {url}: {e}")
        return None


soup_inicio = obtener_soup(f"{URL_BASE}/")
meses = [a.get_text(strip=True) for a in soup_inicio.select("ul.meses li a.mes")] if soup_inicio else []


for mes in meses:
    pagina = 1
    total_paginas = 1

    while pagina <= total_paginas:
        url = f"{URL_BASE}/meses/{mes}/pagina-{pagina}.html"
        soup = obtener_soup(url)
        if not soup:
            break

        if pagina == 1:
            match = re.search(r"Página\s+\d+\s+de\s+(\d+)", soup.get_text())
            if match:
                total_paginas = int(match.group(1))

        for r in soup.select("article.resena"):
            meta = {
                dt.get_text(strip=True).lower(): dd.get_text(strip=True)
                for dt, dd in zip(r.select("dl.metadatos dt"), r.select("dl.metadatos dd"))
            }

            estrellas_el = r.select_one("span.estrellas")
            f_envio_el = r.select_one("time.fecha-envio")
            texto_el = r.select_one("p.texto")

            datos.append({
                "id_resena": r.get("id"),
                "estrellas": int(estrellas_el["data-rating"]) if estrellas_el and estrellas_el.has_attr("data-rating") else None,
                "fecha_envio": f_envio_el["datetime"] if f_envio_el and f_envio_el.has_attr("datetime") else None,
                "idioma": meta.get("idioma"),
                "dispositivo": meta.get("dispositivo"),
                "version": meta.get("versión"),
                "comentario": texto_el.get_text(strip=True) if texto_el else None
            })

        print(f"Mes {mes} - Página {pagina}/{total_paginas} ({len(datos)} reseñas)")
        pagina += 1
        time.sleep(0.4)


df = pd.DataFrame(datos)
df["estrellas"] = df["estrellas"].astype("Int64")
df["fecha_envio"] = pd.to_datetime(df["fecha_envio"], errors="coerce", utc=True)

print("\n--- VALIDACIÓN ---")
print("Registros extraídos:", len(df))
print("Registros no recuperados:", 20719 - len(df))
print("Registros duplicados:", df.duplicated(subset=["id_resena"]).sum())
print("Registros incompletos (sin estrellas o fecha):", df[["estrellas", "fecha_envio"]].isnull().any(axis=1).sum())
print("Registros sin comentario:", df["comentario"].isnull().sum())
print("Registros con estrellas fuera de rango (1-5):", (~df["estrellas"].isin([1, 2, 3, 4, 5])).sum())


os.makedirs("Data", exist_ok=True)
df.to_csv("Data/puzztime_resenas.csv", index=False, encoding="utf-8")
print("\nCSV guardado correctamente en Data/puzztime_resenas.csv")

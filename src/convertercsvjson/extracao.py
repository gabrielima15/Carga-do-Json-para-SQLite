

import sqlite3
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]
NOME_CSV = "Tabela_Escola_2025_V2.csv"


def localizar_csv(raiz: Path, nome_arquivo: str) -> Path:
    direto = raiz / nome_arquivo
    if direto.exists():
        return direto.resolve()

    encontrados = list(raiz.rglob(nome_arquivo))
    if encontrados:
        return encontrados[0].resolve()

    raise FileNotFoundError(
        f"Arquivo '{nome_arquivo}' não encontrado em '{raiz.resolve()}' nem em suas subpastas."
    )


CSV_PATH = localizar_csv(PROJECT_ROOT, NOME_CSV)
DB_PATH = PROJECT_ROOT.resolve() / "censo_escolar_2025.db"

UFS_NORDESTE_SUDESTE = {
    "AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE",
    "ES", "MG", "RJ", "SP",
}

COLUNAS_CENSO = [
    "co_entidade",
    "no_entidade",
    "no_uf",
    "sg_uf",
    "co_uf",
    "no_municipio",
    "co_municipio",
    "nu_ano_censo",
    "qt_mat_bas",
    "qt_mat_inf",
    "qt_mat_fund",
    "qt_mat_med",
    "qt_mat_prof",
    "qt_mat_eja",
    "qt_mat_esp",
]

COLUNAS_TEXTO = {"no_entidade", "no_uf", "sg_uf", "no_municipio"}

DDL_SQL = """
CREATE TABLE IF NOT EXISTS instituicoes_ensino (
    id_instituicao INTEGER PRIMARY KEY AUTOINCREMENT,
    co_entidade INTEGER default 0,
    no_entidade TEXT default '',
    no_uf TEXT default '',
    sg_uf TEXT default '',
    co_uf INTEGER default 0,
    no_municipio TEXT default '',
    co_municipio INTEGER default 0,
    nu_ano_censo INTEGER default 0,
    qt_mat_bas INTEGER DEFAULT 0,
    qt_mat_inf INTEGER DEFAULT 0,
    qt_mat_fund INTEGER DEFAULT 0,
    qt_mat_med INTEGER DEFAULT 0,
    qt_mat_prof INTEGER DEFAULT 0,
    qt_mat_eja INTEGER DEFAULT 0,
    qt_mat_esp INTEGER DEFAULT 0,
    ativo INTEGER DEFAULT 1
);
"""

INSERT_SQL = """
INSERT INTO instituicoes_ensino (
    co_entidade,
    no_entidade,
    no_uf,
    sg_uf,
    co_uf,
    no_municipio,
    co_municipio,
    nu_ano_censo,
    qt_mat_bas,
    qt_mat_inf,
    qt_mat_fund,
    qt_mat_med,
    qt_mat_prof,
    qt_mat_eja,
    qt_mat_esp,
    ativo
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1);
"""


def normalizar_chunk(df: pd.DataFrame) -> pd.DataFrame:
    for col in COLUNAS_CENSO:
        if col not in df.columns:
            df[col] = "" if col in COLUNAS_TEXTO else 0

    df = df[COLUNAS_CENSO].copy()

    df["sg_uf"] = df["sg_uf"].fillna("").astype(str).str.strip().str.upper()
    df = df[df["sg_uf"].isin(UFS_NORDESTE_SUDESTE)].copy()

    if df.empty:
        return df

    for col in COLUNAS_CENSO:
        if col in COLUNAS_TEXTO:
            df[col] = df[col].fillna("").astype(str).str.strip()
        else:
            df[col] = (
                pd.to_numeric(df[col], errors="coerce")
                .fillna(0)
                .astype(int)
            )

    return df


def carregar_dados(csv_path: Path = CSV_PATH, db_path: Path = DB_PATH, chunksize: int = 10_000) -> None:
    if not csv_path.exists():
        raise FileNotFoundError(f"Arquivo CSV não encontrado em: {csv_path}")

    db_path.parent.mkdir(parents=True, exist_ok=True)

    header = pd.read_csv(csv_path, sep=";", encoding="latin1", nrows=0)
    cols_existentes = [c for c in COLUNAS_CENSO if c in header.columns]

    conn = sqlite3.connect(db_path)
    total_inseridos = 0

    try:
        with conn:
            conn.execute(DDL_SQL)
            conn.execute("DELETE FROM instituicoes_ensino;")

        leitor = pd.read_csv(
            csv_path,
            sep=";",
            encoding="latin1",
            usecols=cols_existentes,
            chunksize=chunksize,
            low_memory=False,
        )

        for numero_chunk, chunk in enumerate(leitor, start=1):
            filtrado = normalizar_chunk(chunk)
            if filtrado.empty:
                continue

            registros = list(filtrado.itertuples(index=False, name=None))
            with conn:
                conn.executemany(INSERT_SQL, registros)

            total_inseridos += len(registros)
            print(f"Chunk {numero_chunk} processado | Total acumulado inserido: {total_inseridos}")

        print(f"Carga concluída com sucesso. Registros inseridos: {total_inseridos}")
    finally:
        conn.close()


carregar_dados()

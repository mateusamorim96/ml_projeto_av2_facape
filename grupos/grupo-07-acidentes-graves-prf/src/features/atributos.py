"""Transformações de atributos. Tudo entra no Pipeline do sklearn,
então cada transformação é ajustada só nos dados de treino de cada fold."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MinMaxScaler, OneHotEncoder, StandardScaler


class TracadoParaIndicadores(BaseEstimator, TransformerMixin):
    """Transforma 'reta;declive' em colunas 0/1 (tracado_reta, tracado_declive...).

    A partir de 2021 a PRF registra mais de um traçado por acidente, separados
    por ';'. Os tokens são aprendidos no fit (só no treino) e os que aparecem
    menos de `min_freq` vezes são ignorados.
    """

    def __init__(self, min_freq: int = 30):
        self.min_freq = min_freq

    @staticmethod
    def _tokens(valor) -> list[str]:
        if not isinstance(valor, str) or not valor:
            return []
        return [t.strip() for t in valor.split(";") if t.strip()]

    def fit(self, X, y=None):
        serie = pd.Series(np.asarray(X).ravel())
        contagem = pd.Series([t for v in serie for t in self._tokens(v)]).value_counts()
        self.tokens_ = sorted(contagem[contagem >= self.min_freq].index.tolist())
        return self

    def transform(self, X):
        serie = pd.Series(np.asarray(X).ravel())
        saida = np.zeros((len(serie), len(self.tokens_)), dtype=float)
        indice = {t: i for i, t in enumerate(self.tokens_)}
        for linha, valor in enumerate(serie):
            for t in self._tokens(valor):
                if t in indice:
                    saida[linha, indice[t]] = 1.0
        return saida

    def get_feature_names_out(self, input_features=None):
        return np.array([f"tracado_{t.replace(' ', '_')}" for t in self.tokens_], dtype=object)


def _escalonador(nome: str):
    return {"standard": StandardScaler(), "minmax": MinMaxScaler(), "none": "passthrough"}[nome]


def construir_preprocessador(cfg: dict) -> ColumnTransformer:
    pre = cfg["preprocessamento"]
    atr = cfg["atributos"]
    estrategia_num = {"mediana": "median", "media": "mean", "constante": "constant"}[pre["imputacao_numerica"]]

    numerico = Pipeline([
        ("imputacao", SimpleImputer(strategy=estrategia_num, add_indicator=True)),
        ("escala", _escalonador(pre["escalonamento"])),
    ])
    categorico = Pipeline([
        # nulo vira a categoria "ausente": a falta de informação pode carregar sinal
        ("imputacao", SimpleImputer(strategy="constant", fill_value="ausente")),
        ("onehot", OneHotEncoder(handle_unknown="infrequent_if_exist",
                                 min_frequency=pre["one_hot_min_frequency"],
                                 sparse_output=False)),
    ])
    return ColumnTransformer(
        [
            ("num", numerico, atr["numericos"]),
            ("cat", categorico, atr["categoricos"]),
            ("tracado", TracadoParaIndicadores(min_freq=pre["one_hot_min_frequency"]), [atr["tracado"]]),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )


def colunas_modelo(cfg: dict) -> list[str]:
    atr = cfg["atributos"]
    colunas = atr["numericos"] + atr["categoricos"] + [atr["tracado"]]
    proibidas = set(atr["proibidas"])
    vazamento = proibidas.intersection(colunas)
    if vazamento:
        raise SystemExit(f"colunas proibidas (vazamento) na lista de atributos: {sorted(vazamento)}")
    return colunas


def preparar_X(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    X = df[colunas_modelo(cfg)].copy()
    for c in cfg["atributos"]["categoricos"] + [cfg["atributos"]["tracado"]]:
        X[c] = X[c].astype(object).where(X[c].notna(), np.nan)
    for c in cfg["atributos"]["numericos"]:
        X[c] = pd.to_numeric(X[c], errors="coerce")
    return X

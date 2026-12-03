"""Transformacoes de atributos gerais; estatisticas ajustadas pelo Pipeline."""
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

SOURCE_COLUMNS = ["NU_IDADE_N", "CS_SEXO", "CS_GESTANT", "DT_NOTIFIC", "DT_SIN_PRI"]
NUMERIC = ["idade_anos", "dias_sintomas"]
CATEGORICAL = ["sexo", "gestacao", "mes_notificacao"]


class GeneralFeatures(BaseEstimator, TransformerMixin):
    def __init__(self, max_age=130, max_symptom_days=60):
        self.max_age = max_age
        self.max_symptom_days = max_symptom_days

    def _validate(self, X):
        if set(X.columns) != set(SOURCE_COLUMNS):
            raise ValueError("X deve conter apenas os cinco campos gerais autorizados")

    def fit(self, X, y=None):
        self._validate(X)
        self.feature_names_in_ = np.array(SOURCE_COLUMNS, dtype=object)
        self.n_features_in_ = len(SOURCE_COLUMNS)
        return self

    def transform(self, X):
        self._validate(X)
        encoded = X["NU_IDADE_N"].astype(str)
        valid = encoded.str.fullmatch(r"[1-4][0-9]{3}").fillna(False)
        amount = pd.to_numeric(encoded.str[1:], errors="coerce")
        divisor = encoded.str[0].map({"1": 8766, "2": 365.25, "3": 12, "4": 1})
        age = amount / divisor
        age = age.where(valid & age.between(0, self.max_age))
        notification = pd.to_datetime(X["DT_NOTIFIC"], errors="coerce")
        onset = pd.to_datetime(X["DT_SIN_PRI"], errors="coerce")
        delay = (notification - onset).dt.days.astype(float)
        delay = delay.where(delay.between(0, self.max_symptom_days))
        sex = X["CS_SEXO"].where(X["CS_SEXO"].isin(["F", "M"]), np.nan)
        pregnancy = X["CS_GESTANT"].where(
            X["CS_GESTANT"].isin(["1", "2", "3", "4", "5", "6"]), np.nan
        )
        month = notification.dt.month.map(
            lambda x: str(int(x)) if pd.notna(x) else np.nan
        )
        return pd.DataFrame({
            "idade_anos": age, "dias_sintomas": delay,
            "sexo": sex, "gestacao": pregnancy, "mes_notificacao": month,
        }, index=X.index)

    def get_feature_names_out(self, input_features=None):
        return np.array(NUMERIC + CATEGORICAL, dtype=object)


def source_features(frame):
    return frame.loc[:, SOURCE_COLUMNS].copy()


def build_preprocessor(cfg):
    settings = cfg["preprocessamento"]
    if settings["escalonamento"] != "standard":
        raise ValueError("Escalonamento suportado nesta entrega: standard")
    numeric = Pipeline([
        ("imputer", SimpleImputer(
            strategy=settings["imputacao_numerica"],
            add_indicator=bool(settings["indicador_ausencia_numerica"]),
            keep_empty_features=True,
        )),
        ("scaler", StandardScaler()),
    ])
    categorical = Pipeline([
        ("imputer", SimpleImputer(
            strategy="constant",
            fill_value=settings["imputacao_categorica"],
            keep_empty_features=True,
        )),
        ("encoder", OneHotEncoder(
            handle_unknown="ignore",
            min_frequency=int(settings["one_hot_min_frequency"]),
            sparse_output=False,
        )),
    ])
    columns = ColumnTransformer([
        ("numeric", numeric, NUMERIC),
        ("categorical", categorical, CATEGORICAL),
    ], remainder="drop", verbose_feature_names_out=True)
    return Pipeline([
        ("general", GeneralFeatures(
            max_age=settings["idade_maxima_anos"],
            max_symptom_days=settings["dias_sintomas_maximo"],
        )),
        ("columns", columns),
    ])

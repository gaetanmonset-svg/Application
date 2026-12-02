"""Validation des entrées API — messages en français, par champ."""
import re
from datetime import date

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
CODE_RE = re.compile(r"^[A-Za-z0-9_-]{1,20}$")


class ValidationError(Exception):
    def __init__(self, fields, message="Données invalides"):
        super().__init__(message)
        self.fields = fields
        self.message = message


class Validator:
    """Accumule les erreurs pour tout renvoyer en une fois."""

    def __init__(self, data, partial=False):
        if not isinstance(data, dict):
            raise ValidationError({"_": "Corps JSON attendu"})
        self.data = data
        self.partial = partial
        self.errors = {}
        self.out = {}

    def _present(self, name):
        return name in self.data

    def _skip(self, name):
        return self.partial and not self._present(name)

    def text(self, name, required=False, max_len=500, default=""):
        if self._skip(name):
            return
        v = self.data.get(name)
        if v is None:
            v = ""
        if not isinstance(v, (str, int, float)):
            self.errors[name] = "Texte attendu"
            return
        v = str(v).strip()
        if required and not v:
            self.errors[name] = "Champ obligatoire"
            return
        if len(v) > max_len:
            self.errors[name] = f"{max_len} caractères maximum"
            return
        self.out[name] = v if v else default

    def email(self, name, required=False):
        self.text(name, required=required, max_len=200)
        v = self.out.get(name)
        if v and not EMAIL_RE.match(v):
            self.errors[name] = "Adresse e-mail invalide"
            self.out.pop(name, None)

    def choice(self, name, allowed, required=True, default=None):
        if self._skip(name):
            return
        v = self.data.get(name)
        if v in (None, ""):
            if required and default is None:
                self.errors[name] = "Champ obligatoire"
                return
            if default is not None:
                self.out[name] = default
            elif not required:
                self.out[name] = None
            return
        if v not in allowed:
            self.errors[name] = "Valeur non autorisée"
            return
        self.out[name] = v

    def number(self, name, required=False, minimum=0.0, maximum=1e12, integer=False, default=0):
        if self._skip(name):
            return
        v = self.data.get(name)
        if v in (None, ""):
            if required:
                self.errors[name] = "Champ obligatoire"
                return
            self.out[name] = default
            return
        if isinstance(v, bool):
            self.errors[name] = "Nombre attendu"
            return
        try:
            if isinstance(v, str):
                v = v.replace(" ", "").replace(" ", "").replace(",", ".")
            n = float(v)
        except (TypeError, ValueError):
            self.errors[name] = "Nombre attendu"
            return
        if n != n or n in (float("inf"), float("-inf")):
            self.errors[name] = "Nombre attendu"
            return
        if integer:
            if n != int(n):
                self.errors[name] = "Nombre entier attendu"
                return
            n = int(n)
        if n < minimum:
            self.errors[name] = f"Doit être ≥ {minimum:g}"
            return
        if n > maximum:
            self.errors[name] = f"Doit être ≤ {maximum:g}"
            return
        self.out[name] = n

    def date(self, name, required=False):
        if self._skip(name):
            return
        v = self.data.get(name)
        if v in (None, ""):
            if required:
                self.errors[name] = "Champ obligatoire"
                return
            self.out[name] = None
            return
        try:
            self.out[name] = date.fromisoformat(str(v)[:10]).isoformat()
        except ValueError:
            self.errors[name] = "Date invalide (AAAA-MM-JJ)"

    def check(self):
        if self.errors:
            raise ValidationError(self.errors)
        return self.out

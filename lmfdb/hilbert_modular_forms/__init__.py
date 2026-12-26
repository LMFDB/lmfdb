
from lmfdb.app import app
from flask import Blueprint

hmf_page = Blueprint("hmf", __name__, template_folder='templates', static_folder="static")


@hmf_page.context_processor
def body_class():
    return {'body_class': 'hmf'}

from . import hilbert_modular_form
assert hilbert_modular_form
from . import hmf_spaces
assert hmf_spaces

app.register_blueprint(hmf_page, url_prefix="/ModularForm/GL2/TotallyReal")

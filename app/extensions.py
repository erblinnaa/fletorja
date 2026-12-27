from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect


db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
login_manager.login_view = "main.login"
login_manager.login_message = "Ju lutem hyni në llogari për të vazhduar."
login_manager.login_message_category = "warning"
csrf = CSRFProtect()
# Numëron në memorie; me disa procese serveri duhet një ruajtje e përbashkët.
limiter = Limiter(key_func=get_remote_address)

import random
import time

from datetime import datetime, timezone
from sqlalchemy import select
from app.database import SessionLocal
from app.models import Machine, SimulatorEvents
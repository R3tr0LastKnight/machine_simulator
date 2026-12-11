from app.database import Base, engine

from app.models import Machine

def create_tables():

    Base.metadata.create_all(bind=engine)

    print("Database tables created successfully.")

if __name__ == "__main__":
    create_tables()
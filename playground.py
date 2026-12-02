import os
from dotenv import load_dotenv
from sqlalchemy import create_engine ,text , Column , Integer , String
from sqlalchemy.orm import DeclarativeBase , sessionmaker

#Step-1 -> get the URL from .env file
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
print(DATABASE_URL)

#Step-2 -> Engine (Road to the database)

engine = create_engine(DATABASE_URL)
with engine.connect() as conn:
  version = conn.execute(text("Select version()")).scalar()
  print(f"Connected to {version.split(",")[0]}")

"""
Step-3
Declarative -> You declare(describe) what a table look like
Base -> It's the parent class everything you built on top of this
"""

class Base(DeclarativeBase):
  pass

class StudentDB(Base):
  __tablename__ = "students_records"
  id = Column(String, primary_key=True)
  name = Column(String(50) , nullable=False)
  age = Column(Integer , nullable=False)
  course = Column(String(50) , nullable=False)
  marks= Column(Integer , nullable=False)
  email = Column(String , unique=True , nullable=False)

Base.metadata.create_all(bind=engine)
print("Table ready..")

"""
Step-4 : Session - One visit , Open , do work , commit ,close
"""

SessionLocal = sessionmaker(bind=engine)

db= SessionLocal()

if db.get(StudentDB , "S001") is None:
  db.add(StudentDB(id="S001" , name="Aarav Singh" , age=23 , course="Data Science" , marks = 98 , email="Arav@yahoo.com"))
  db.commit()


#Read it back
for i in db.query(StudentDB).all():
  print(i.id , i.name , i.age , i.course , i.marks, i.email)

#Update
aarav = db.get(StudentDB , "S001")
aarav.marks = 90
db.commit()
print(aarav.marks)
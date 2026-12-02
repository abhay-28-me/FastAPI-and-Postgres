import os
from dotenv import load_dotenv
from sqlalchemy import create_engine ,text , Column , Integer , String , func
from sqlalchemy.orm import DeclarativeBase , sessionmaker , Session 
from pydantic import BaseModel , Field , EmailStr , field_validator , ConfigDict , computed_field
from fastapi import HTTPException , FastAPI , Path , Depends , Query 
from sqlalchemy.exc import IntegrityError
from fastapi.middleware.cors import CORSMiddleware

"""
Part-1 : Load Database URL from .env file
"""

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

"""
Part-2 : Create the Engine
"""
engine = create_engine(DATABASE_URL)
with engine.connect() as conn:
  version = conn.execute(text("Select version()")).scalar()
  print(f"Connected to {version.split(",")[0]}")


"""
Part-3 : Create SessionLocal and Base
"""
SessionLocal = sessionmaker(bind=engine)
db = SessionLocal()

class Base(DeclarativeBase):
  pass

"""
Part-4 : Create the Student DB table
"""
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
Part-5 : Pydantic schemas for input(StudentCreate , StudentUpdate)
"""
class StudentCreate(BaseModel):
  id : str = Field(..., max_length=50 , min_length=0)
  name : str = Field(... , max_length= 100 , min_length= 0)
  age: int = Field(..., gt=0 , le=100)
  course : str = Field(..., max_length=100 , min_length=0)
  marks : int = Field(..., gt=0 , le=100)
  email : EmailStr

  @field_validator("name")
  @classmethod
  def check_name(cls, value):
    if not value.replace(" ","").isalpha():
      raise ValueError("Name must consist space and letters")
    return value.title()

class StudentUpdate(BaseModel):
  name : str | None = Field(None, max_length= 100 , min_length= 0)
  age: int | None= Field(None, gt=0 , le=100)
  course : str | None= Field(None, max_length=100 , min_length=0)
  marks : int | None = Field(None , gt=0 , le=100)
  email : EmailStr | None = None

  @field_validator("name")
  @classmethod
  def check_name(cls, value):
    if not value.replace(" ","").isalpha():
      raise ValueError("Name must consist space and letters")
    return value.title()

"""
Part-6 : Pydantic schemas for output (StudentResponse , StudentPage , Message)
"""
#from_attributes = True lets the Pydantic read students.marks(an object) , not student["marks"](a dict)
class StudentResponse(StudentCreate):
  model_config = ConfigDict(from_attributes=True)

  @computed_field
  @property
  def grade(self) -> str:
    if self.marks >= 90:
      return "A+"
    elif self.marks >=80:
      return "A"
    elif self.marks >=70:
      return "B"
    elif self.marks >=60:
      return "C"
    elif self.marks >=50:
      return "D"
    else:
      return "F"

"""
Part-7 : get_db() - one session per request
"""
#Opens a session , gives it to the endpoint , always closes it , replace load_date / save_date
#Opens a session , pauses at the yield while the endpoint does its work and once the endpoint has finished its work , the session will be closed

def get_db():
  db = SessionLocal()
  try:
    yield db
  finally:
    db.close()

"""
Part-8 : Create the FastAPI app
"""
app = FastAPI()
app.add_middleware(
  CORSMiddleware,
  allow_origins =["*"],
  allow_headers = ["*"],
  allow_methods = ["*"],
)
"""
Part-9 : GET one student
"""
#Depends(get_db) means: "Before running this endpoint  , run the get_db() function and give me what it returns"
@app.get("/students/{student_id}" , response_model=StudentResponse , tags=["GET ROUTE"])
def get_student(
    student_id: str = Path(...,description="Id of the student" ,examples=["S001"]),
    db : Session = Depends(get_db)
):
  student = db.get(StudentDB , student_id)
  if student is None :
    raise HTTPException(
      status_code=404,
      detail=f"Student with '{student_id}' is not present.'"
    )
  return student

"""
Part-10 : Create a new Student
"""
@app.post("/create" , response_model = StudentResponse , tags=["POST ROUTE"])
def create_student(student : StudentCreate , 
                   db : Session = Depends(get_db)):
  if db.get(StudentDB , student.id):
    raise HTTPException(
      status_code=400,
      detail=f"Student with id '{student.id}' already exist"
    )
  new_student = StudentDB(**student.model_dump())
  db.add(new_student)
  try:
    db.commit()
  except IntegrityError :
    db.rollback()
    raise HTTPException(
      status_code=400,
      detail=f"Student with Email '{student.email}' already exist"
    )
  db.refresh(new_student)
  return new_student

"""
Part-11 : Update a Student
"""
@app.put("/update/{student_id}" , response_model=StudentResponse , tags=["PUT ROUTE"])
def update_student(
    student_update: StudentUpdate,
    student_id = Path(... , description="Id of the Student" , examples=["S001"]),
    db : Session = Depends(get_db)
):
  student = db.get(StudentDB , student_id)
  if student is None:
    raise HTTPException(
      status_code=400 ,
      detail= f"Student with '{student_id} doesn't Exist."
    )
  changes = student_update.model_dump(exclude_unset = True)

  for key , value in changes.items():
    setattr(student , key  , value)
  try:
    db.commit()
  except IntegrityError :
    db.rollback()
    raise HTTPException(
      status_code=400,
      detail=f"Student with Email '{student.email}' already exist"
    )
  db.refresh(student)
  return student

"""
Part-12 : Delete a Student
"""
@app.delete("/delete/{student_id}", tags=["DELETE ROUTE"])
def delete_student(
    student_id : str = Path(... , description="Id of the Student" , examples=["S001"]),
    db : Session = Depends(get_db)
):
  student = db.get(StudentDB , student_id)
  if student is None:
    raise HTTPException(
      status_code=404,
      detail=f"Student with '{student_id}' doesn't exist."
    )
  db.delete(student)
  db.commit()
  return {"Message":"Student with id '{student_id}' successfully deleted'"}

"""
Part-13 : Get all students (filter + sort + paginate)
"""

SORT_FIELD = ["age","marks","name"]
SORT_ORDER = ["asc" ,"desc"]
@app.get("/students", tags=["GET ROUTE"])
def get_all(
  course: str | None= Query(None, description="Course of the student" , examples=["S001"]),
  sort_by: str | None = Query(None, description="Sorted by marks , age or name" ),
  order_by: str = Query("asc", description="Sorted in asc or desc order" ),
  page : int = Query(1 , ge=1 , le=100 , description="Which page are you on ?"),
  limit: int = Query(2 , ge=1 , le=100 , description="No of records in a single page")
):
  if sort_by is not None and sort_by not in SORT_FIELD:
    raise HTTPException(
      status_code=400,
      detail=f"Invalid Sorting Field '{sort_by}', Choose from {SORT_FIELD}"
    )
  if order_by not in SORT_ORDER:
    raise HTTPException(
      status_code=400,
      detail=f"Invalid order_by '{order_by}', Choose from {SORT_ORDER}"
    )
  query = db.query(StudentDB) #SELECT * from student_records
  if course:
    query = query.filter(func.lower(StudentDB.course )== course.lower())

  total_student = query.count()

  if sort_by:
    column = getattr(StudentDB , sort_by)
    if order_by == "desc":
      query = query.order_by(column.desc())
    else:
      query = query.order_by(column.asc())

  else:
    query=query.order_by(StudentDB.id)

  start = (page-1)*limit
  students = query.offset(start).limit(limit).all()

  return {
    "page": page,
    "limit" : limit,
    "total_students" : total_student,
    "students" : students
  }

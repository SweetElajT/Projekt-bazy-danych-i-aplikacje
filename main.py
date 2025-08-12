from fastapi import FastAPI, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func
from database import get_db, Base, engine
from models import Book, User, Loan

Base.metadata.create_all(bind=engine)

app = FastAPI()

class BookCreate(BaseModel):
    id: int | None = None
    title: str
    available: bool = True

class BookUpdate(BaseModel):
    title: str
    available: bool

class BookPartialUpdate(BaseModel):
    title: str | None = None
    available: bool | None = None

class UserCreate(BaseModel):
    id: int | None = None
    name: str

class UserUpdate(BaseModel):
    name: str

class UserPartialUpdate(BaseModel):
    name: str | None = None

class BookBorrow(BaseModel):
    book_id: int
    user_id: int

class BookReturn(BaseModel):
    book_id: int

@app.get("/books")
def get_books(db: Session = Depends(get_db)):
    books = db.query(Book).all()
    return [{"id": book.id, "title": book.title, "available": book.available} for book in books]

@app.post("/books")
def create_book(book: BookCreate, db: Session = Depends(get_db)):
    with db.begin():
        if book.id is not None:
            if db.query(Book).filter(Book.id == book.id).first():
                raise HTTPException(status_code=400, detail="ID already exists")
            new_book = Book(id=book.id, title=book.title, available=book.available)
        else:
            max_id = db.query(func.max(Book.id)).scalar()
            next_id = (max_id if max_id is not None else 0) + 1
            new_book = Book(id=next_id, title=book.title, available=book.available)
        db.add(new_book)
    db.refresh(new_book)
    return {"message": "Book added", "title": book.title, "id": new_book.id}

@app.put("/books/{book_id}")
def update_book(book_id: int, book: BookUpdate, db: Session = Depends(get_db)):
    with db.begin():
        db_book = db.query(Book).filter(Book.id == book_id).first()
        if not db_book:
            raise HTTPException(status_code=404, detail="Book not found")
        db_book.title = book.title
        db_book.available = book.available
    return {"message": "Book updated", "id": book_id, "title": book.title, "available": book.available}

@app.patch("/books/{book_id}")
def partial_update_book(book_id: int, book: BookPartialUpdate, db: Session = Depends(get_db)):
    with db.begin():
        db_book = db.query(Book).filter(Book.id == book_id).first()
        if not db_book:
            raise HTTPException(status_code=404, detail="Book not found")
        if book.title is not None:
            db_book.title = book.title
        if book.available is not None:
            db_book.available = book.available
    return {"message": "Book partially updated", "id": book_id, "title": db_book.title, "available": db_book.available}

@app.post("/users")
def create_user(user: UserCreate, db: Session = Depends(get_db)):
    with db.begin():
        if user.id is not None:
            if db.query(User).filter(User.id == user.id).first():
                raise HTTPException(status_code=400, detail="ID already exists")
            new_user = User(id=user.id, name=user.name)
        else:
            max_id = db.query(func.max(User.id)).scalar()
            next_id = (max_id if max_id is not None else 0) + 1
            new_user = User(id=next_id, name=user.name)
        db.add(new_user)
    db.refresh(new_user)
    return {"message": "User added", "name": user.name, "id": new_user.id}

@app.put("/users/{user_id}")
def update_user(user_id: int, user: UserUpdate, db: Session = Depends(get_db)):
    with db.begin():
        db_user = db.query(User).filter(User.id == user_id).first()
        if not db_user:
            raise HTTPException(status_code=404, detail="User not found")
        db_user.name = user.name
    return {"message": "User updated", "id": user_id, "name": user.name}

@app.patch("/users/{user_id}")
def partial_update_user(user_id: int, user: UserPartialUpdate, db: Session = Depends(get_db)):
    with db.begin():
        db_user = db.query(User).filter(User.id == user_id).first()
        if not db_user:
            raise HTTPException(status_code=404, detail="User not found")
        if user.name is not None:
            db_user.name = user.name
    return {"message": "User partially updated", "id": user_id, "name": db_user.name}

@app.post("/books/borrow")
def borrow_book(borrow: BookBorrow, db: Session = Depends(get_db)):
    with db.begin():
        book = db.query(Book).filter(Book.id == borrow.book_id).first()
        user = db.query(User).filter(User.id == borrow.user_id).first()
        if not book:
            raise HTTPException(status_code=404, detail="Book not found")
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        if not book.available:
            raise HTTPException(status_code=400, detail="Book already borrowed")
        book.available = False
        loan = Loan(book_id=borrow.book_id, user_id=borrow.user_id)
        db.add(loan)
    return {"message": "Book borrowed", "book_id": borrow.book_id, "user_id": borrow.user_id}

@app.post("/books/return")
def return_book(return_data: BookReturn, db: Session = Depends(get_db)):
    with db.begin():
        book = db.query(Book).filter(Book.id == return_data.book_id).first()
        if not book:
            raise HTTPException(status_code=404, detail="Book not found")
        if book.available:
            raise HTTPException(status_code=400, detail="Book is already available")
        loan = db.query(Loan).filter(Loan.book_id == return_data.book_id).first()
        if not loan:
            raise HTTPException(status_code=400, detail="No active loan for this book")
        book.available = True
        db.delete(loan)
    return {"message": "Book returned", "book_id": return_data.book_id}

@app.delete("/books/{book_id}")
def delete_book(book_id: int, db: Session = Depends(get_db)):
    with db.begin():
        book = db.query(Book).filter(Book.id == book_id).first()
        if not book:
            raise HTTPException(status_code=404, detail="Book not found")
        if not book.available:
            raise HTTPException(status_code=400, detail="Cannot delete a borrowed book")
        db.delete(book)
    return {"message": "Book deleted", "book_id": book_id}

@app.get("/users")
def get_users(db: Session = Depends(get_db)):
    users = db.query(User).all()
    return [{"id": user.id, "name": user.name} for user in users]

@app.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db)):
    with db.begin():
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        if db.query(Loan).filter(Loan.user_id == user_id).first():
            raise HTTPException(status_code=400, detail="Cannot delete user with active loans")
        db.delete(user)
    return {"message": "User deleted", "user_id": user_id}

@app.get("/loans")
def get_loans(db: Session = Depends(get_db)):
    loans = db.query(Loan).join(Book).join(User).all()
    return [
        {
            "book_id": loan.book_id,
            "book_title": loan.book.title,
            "user_id": loan.user_id,
            "user_name": loan.user.name
        }
        for loan in loans
    ]
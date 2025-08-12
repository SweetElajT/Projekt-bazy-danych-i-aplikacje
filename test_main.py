from fastapi.testclient import TestClient
from main import app
from database import get_db, engine, Base
from models import Book, User, Loan
from sqlalchemy.orm import sessionmaker
from sqlalchemy import create_engine

TEST_DATABASE_URL = "sqlite:///test_library.db"
test_engine = create_engine(TEST_DATABASE_URL)
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

def override_get_db():
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)

# Clean the database before each test
def setup_function():
    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

def test_create_user_with_custom_id():
    response = client.post("/users", json={"id": 5, "name": "Kasia"})
    assert response.status_code == 200
    assert response.json() == {"message": "User added", "name": "Kasia", "id": 5}

def test_create_user_without_id():
    response = client.post("/users", json={"name": "Martyna"})
    assert response.status_code == 200
    assert response.json() == {"message": "User added", "name": "Martyna", "id": 1}

def test_get_users():
    client.post("/users", json={"name": "Kasia"})
    client.post("/users", json={"name": "Martyna"})
    response = client.get("/users")
    assert response.status_code == 200
    expected = [
        {"id": 1, "name": "Kasia"},
        {"id": 2, "name": "Martyna"}
    ]
    assert response.json() == expected

def test_create_book():
    response = client.post("/books", json={"title": "Test Book", "available": True})
    assert response.status_code == 200
    assert response.json() == {"message": "Book added", "title": "Test Book", "id": 1}

def test_borrow_book():
    client.post("/users", json={"name": "Kasia"})
    client.post("/books", json={"title": "Borrow Test", "available": True})
    response = client.post("/books/borrow", json={"book_id": 1, "user_id": 1})
    assert response.status_code == 200
    assert response.json() == {"message": "Book borrowed", "book_id": 1, "user_id": 1}
    books = client.get("/books").json()
    assert books[0]["available"] is False

def test_return_book():
    client.post("/users", json={"name": "Kasia"})
    client.post("/books", json={"title": "Return Test", "available": True})
    client.post("/books/borrow", json={"book_id": 1, "user_id": 1})
    response = client.post("/books/return", json={"book_id": 1})
    assert response.status_code == 200
    assert response.json() == {"message": "Book returned", "book_id": 1}
    books = client.get("/books").json()
    assert books[0]["available"] is True

def test_delete_book():
    client.post("/books", json={"title": "Delete Test", "available": True})
    response = client.delete("/books/1")
    assert response.status_code == 200
    assert response.json() == {"message": "Book deleted", "book_id": 1}
    books = client.get("/books").json()
    assert not any(book["id"] == 1 for book in books)

def test_delete_borrowed_book_fails():
    client.post("/users", json={"name": "Kasia"})
    client.post("/books", json={"title": "Borrowed Delete Test", "available": True})
    client.post("/books/borrow", json={"book_id": 1, "user_id": 1})
    response = client.delete("/books/1")
    assert response.status_code == 400
    assert response.json()["detail"] == "Cannot delete a borrowed book"

def test_delete_user():
    client.post("/users", json={"name": "Kasia"})
    response = client.delete("/users/1")
    assert response.status_code == 200
    assert response.json() == {"message": "User deleted", "user_id": 1}
    users = client.get("/users").json()
    assert not any(user["id"] == 1 for user in users)

def test_delete_user_with_active_loan_fails():
    client.post("/users", json={"name": "Kasia"})
    client.post("/books", json={"title": "Borrowed Book", "available": True})
    client.post("/books/borrow", json={"book_id": 1, "user_id": 1})
    response = client.delete("/users/1")
    assert response.status_code == 400
    assert response.json()["detail"] == "Cannot delete user with active loans"

def test_get_loans():
    # Dodaj użytkownika i książkę
    client.post("/users", json={"name": "Kasia"})
    client.post("/books", json={"title": "Test Book", "available": True})
    # Wypożycz książkę
    client.post("/books/borrow", json={"book_id": 1, "user_id": 1})
    # Pobierz listę wypożyczeń
    response = client.get("/loans")
    assert response.status_code == 200
    expected = [
        {
            "book_id": 1,
            "book_title": "Test Book",
            "user_id": 1,
            "user_name": "Kasia"
        }
    ]
    assert response.json() == expected


def test_update_book():
    client.post("/books", json={"title": "Old Title", "available": True})
    response = client.put("/books/1", json={"title": "New Title", "available": False})
    assert response.status_code == 200
    assert response.json() == {"message": "Book updated", "id": 1, "title": "New Title", "available": False}
    book = client.get("/books").json()[0]
    assert book == {"id": 1, "title": "New Title", "available": False}

def test_partial_update_book():
    client.post("/books", json={"title": "Old Title", "available": True})
    response = client.patch("/books/1", json={"title": "New Title"})
    assert response.status_code == 200
    assert response.json() == {"message": "Book partially updated", "id": 1, "title": "New Title", "available": True}
    book = client.get("/books").json()[0]
    assert book == {"id": 1, "title": "New Title", "available": True}

def test_update_user():
    client.post("/users", json={"name": "Old Name"})
    response = client.put("/users/1", json={"name": "New Name"})
    assert response.status_code == 200
    assert response.json() == {"message": "User updated", "id": 1, "name": "New Name"}
    user = client.get("/users").json()[0]
    assert user == {"id": 1, "name": "New Name"}

def test_partial_update_user():
    client.post("/users", json={"name": "Old Name"})
    response = client.patch("/users/1", json={"name": "New Name"})
    assert response.status_code == 200
    assert response.json() == {"message": "User partially updated", "id": 1, "name": "New Name"}
    user = client.get("/users").json()[0]
    assert user == {"id": 1, "name": "New Name"}
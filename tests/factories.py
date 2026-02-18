from typing import Optional, Dict, Any, List


class UserFactory:
    CATEGORIES = ["electronics", "clothing", "books", "home", "sports"]

    def __init__(self):
        self._counter = 0

    def reset(self):
        self._counter = 0

    def build(
        self,
        email: Optional[str] = None,
        password: str = "SecurePass123",
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        self._counter += 1
        return {
            "email": email or f"user{self._counter}@example.com",
            "password": password,
            "first_name": first_name or f"Test{self._counter}",
            "last_name": last_name or f"User{self._counter}",
        }

    def build_invalid_email(self) -> Dict[str, Any]:
        return self.build(email="invalid-email-format")

    def build_short_password(self) -> Dict[str, Any]:
        return self.build(password="short")

    def build_login(
        self,
        email: str = "user@example.com",
        password: str = "SecurePass123",
    ) -> Dict[str, Any]:
        return {"email": email, "password": password}


class ItemFactory:
    CATEGORIES = ["electronics", "clothing", "books", "home", "sports"]
    STATUSES = ["active", "inactive", "out_of_stock"]

    def __init__(self):
        self._counter = 0

    def reset(self):
        self._counter = 0

    def build(
        self,
        name: Optional[str] = None,
        description: Optional[str] = None,
        category: Optional[str] = None,
        status: str = "active",
        price: Optional[float] = None,
        quantity: Optional[int] = None,
    ) -> Dict[str, Any]:
        self._counter += 1
        data = {
            "name": name or f"Test Item {self._counter}",
            "category": category or self.CATEGORIES[self._counter % len(self.CATEGORIES)],
            "status": status,
        }
        if description is not None:
            data["description"] = description
        if price is not None:
            data["price"] = price
        if quantity is not None:
            data["quantity"] = quantity
        return data

    def build_electronics(self, **kwargs) -> Dict[str, Any]:
        defaults = {"category": "electronics", "price": 999.99, "quantity": 10}
        defaults.update(kwargs)
        return self.build(**defaults)

    def build_clothing(self, **kwargs) -> Dict[str, Any]:
        defaults = {"category": "clothing", "price": 49.99, "quantity": 100}
        defaults.update(kwargs)
        return self.build(**defaults)

    def build_book(self, **kwargs) -> Dict[str, Any]:
        defaults = {"category": "books", "price": 29.99, "quantity": 50}
        defaults.update(kwargs)
        return self.build(**defaults)

    def build_invalid_empty_name(self) -> Dict[str, Any]:
        return self.build(name="")

    def build_invalid_status(self) -> Dict[str, Any]:
        data = self.build()
        data["status"] = "invalid_status"
        return data

    def build_update(
        self,
        name: Optional[str] = None,
        description: Optional[str] = None,
        category: Optional[str] = None,
        status: Optional[str] = None,
        price: Optional[float] = None,
        quantity: Optional[int] = None,
    ) -> Dict[str, Any]:
        data = {}
        if name is not None:
            data["name"] = name
        if description is not None:
            data["description"] = description
        if category is not None:
            data["category"] = category
        if status is not None:
            data["status"] = status
        if price is not None:
            data["price"] = price
        if quantity is not None:
            data["quantity"] = quantity
        return data

    def build_batch(self, count: int, **kwargs) -> List[Dict[str, Any]]:
        return [self.build(**kwargs) for _ in range(count)]


class TokenFactory:
    def build_refresh_request(self, refresh_token: str) -> Dict[str, Any]:
        return {"refresh_token": refresh_token}

    def build_invalid_refresh_request(self) -> Dict[str, Any]:
        return {"refresh_token": "invalid.token.here"}

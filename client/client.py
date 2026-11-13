import os

import requests

# The client only talks to the front-end service
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5000")


def search():
    """Ask for a topic and print the matching books."""
    topic = input("Topic: ").strip()
    response = requests.get(f"{FRONTEND_URL}/search/{topic}")
    books = response.json()

    if not books:
        print("No books found for this topic.")
        return

    print(f"\nBooks about '{topic}':")
    for book in books:
        print(f"  [{book['id']}] {book['title']}")


def info():
    """Ask for a book id and print its details."""
    item_id = input("Book id: ").strip()
    response = requests.get(f"{FRONTEND_URL}/info/{item_id}")
    data = response.json()

    if response.status_code == 200:
        print(f"Title: {data['title']}")
        print(f"Price: ${data['price']:.2f}")
        print(f"Quantity: {data['quantity']}")
    else:
        print(f"Error: {data['error']}")


def purchase():
    """Ask for a book id and try to buy it."""
    item_id = input("Book id: ").strip()
    response = requests.post(f"{FRONTEND_URL}/purchase/{item_id}")
    data = response.json()

    if response.status_code == 200:
        print(f"{data['message']} (order #{data['order_id']})")
    else:
        print(f"Error: {data['error']}")


def main():
    while True:
        print("\n=== Bazar.com ===")
        print("1. Search by topic")
        print("2. Get book info")
        print("3. Purchase a book")
        print("4. Exit")
        choice = input("Choose: ").strip()

        try:
            if choice == "1":
                search()
            elif choice == "2":
                info()
            elif choice == "3":
                purchase()
            elif choice == "4":
                print("Goodbye!")
                break
            else:
                print("Invalid choice, try again.")
        except requests.exceptions.ConnectionError:
            print(f"Error: cannot reach the front-end at {FRONTEND_URL}. Is it running?")
        except ValueError:
            print("Error: unexpected response (did you enter a valid number?)")


if __name__ == "__main__":
    main()
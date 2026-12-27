from app import create_app

app = create_app()


if __name__ == "__main__":
    # Vetem ky kompjuter. Debug ndizet vetem me FLASK_DEBUG=1.
    app.run(host="127.0.0.1")

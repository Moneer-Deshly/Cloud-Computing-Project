import connexion
from flask_cors import CORS

app = connexion.FlaskApp(__name__, specification_dir='.')
app.add_api('chat-api.yaml')

# Still add basic CORS headers for non-preflight cases
CORS(app.app, resources={r"/*": {"origins": "*"}})

if __name__ == "__main__":
    app.run(port=8080)

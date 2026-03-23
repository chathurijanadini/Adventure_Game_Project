## Adventure Math Quest

**Adventure Math Quest** is a 2D educational adventure game built with **Python** and **Pygame** 

Progress through the level is blocked by puzzle gates. Interacting with each gate fetches a **live puzzle from the Heart Game API**, and solving it correctly unlocks the path and increases your score. A **global leaderboard** stores scores per user, and an optional **weather integration** adapts the environment to the player’s city.

### 1. How to run

1. **Install Python 3.10+** (or newer).


```bash
cd ADVENTUREMATHGAME
pip install -r requirements.txt
python game.py
```

3. Make sure the background image exists at one of these locations (recommended in bold):
   - **`assets/backgrounds/welcome.png`** (organized assets layout)
   - `assets/background images/welcome.png` (legacy fallback)
   - `assets/background_images/welcome.png` (legacy fallback)
   - `assets/background/welcome.png` (legacy fallback)
   - `assets/welcome.png` (legacy fallback)

The game uses `welcome.png` as the background for **all pages**.

### 2. Controls and game flow

- **Welcome Page**  
  - Shows the game title and “Start Adventure” button.  
  - Press **Enter** or click the button to go to **Login**.

- **Login / Register (Virtual Identity)**  
  - Login page: username + password fields, buttons for **Login** and **Register**.  
  - Register page: username, password, and optional **City** for weather theming.  
  - Passwords are **hashed with salt** and stored in a local SQLite database (no plain-text storage).  
  - On successful login, the username is stored in the session context and used for scores and leaderboard.

- **Main Menu**  
  - Buttons:
    - **Start Adventure** → gameplay scene
    - **Instructions** → instructions page
    - **Leaderboard** → top scores
    - **Logout** → back to login  
  - Shows **current user** and, when configured, **live weather** for the user’s city.

- **Instructions Page**  
  - Explains movement, gate interaction, puzzle solving, weather, and identity features.  
  - Back button (and `ESC`) returns to the main menu.

- **Leaderboard Page**  
  - Displays the **top 10 scores** ordered by score (and time).  
  - Back button (and `ESC`) returns to the main menu.

- **Gameplay (Event-driven + Interoperability)**  
  - Move the player with **arrow keys**.  
  - Approach a gate and press **SPACE** to request a puzzle.  
  - A panel opens with a **Heart Game puzzle image** and a text field.  
  - Type the missing number and press **Enter** to submit.  
  - Correct answer → gate opens, score +100.  
  - Wrong answer → attempts decrease; reaching 0 ends the run.  
  - Level completion (all gates open or attempts used) records the score in the leaderboard for the current user.

### 3. APIs and interoperability

- **Heart Game API**  
  - Used via `services/heart_api.py`.  
  - The client requests JSON from `http://marcconrad.com/uob/heart/api.php`, containing:
    - `question`: URL of the puzzle image
    - `solution`: correct missing number
    - `carrots`: difficulty indicator  
  - The service module stays **pure-python** (no Pygame types). The gameplay scene converts the raw `image_bytes` into a `pygame.Surface`, which keeps the **UI decoupled from the API client**.

- **OpenWeather API (optional)**  
  - Implemented in `services/weather_api.py`.  
  - Reads `OPENWEATHER_API_KEY` from the environment:

    ```bash
    set OPENWEATHER_API_KEY=YOUR_KEY_HERE   # Windows (PowerShell / CMD)
    ```
  - Alternative: create `openweather_key.txt` in the project root and put the key on the first line.

  - When a user has a city configured, the login flow requests current weather and stores it in `GameContext`.  
  - The Main Menu shows something like:  
    `Weather in London: Light Rain, 12.3°C`  
  - This demonstrates **interoperability** with a second external REST service.

### 4. Data, virtual identity, and security

- **Data storage (`data/storage.py`)**
  - Uses **SQLite** (local file `data/adventure_math_quest.db`) as the data layer.  
  - Tables:
    - `users(username, password_hash, salt, city, created_at)`
    - `scores(username, score, created_at)`

- **Virtual identity (login / register)**  
  - `create_user()`:
    - generates a random salt with `secrets.token_hex(16)`
    - hashes `salt + password` using `sha256`
    - stores only `password_hash` and `salt`, **never** the raw password  
  - `verify_login()`:
    - loads the user’s salt, recomputes the hash, and compares it.  
  - The logged‑in username is held in `GameContext` and used to associate scores with a **virtual identity**.

### 5. Software design principles (Low coupling, high cohesion)

- **Three-tier structure**
  - **UI Layer**: `ui/scenes.py`, `ui/components.py` (Pygame scenes & widgets).  
  - **Service Layer**: `services/heart_api.py`, `services/weather_api.py` (HTTP clients and domain logic).  
  - **Data Layer**: `data/storage.py` (SQLite, hashing, leaderboard queries).

### 5.1 Folder structure (organized)

```text
ADVENTUREMATHGAME1/
  assets/
    backgrounds/   # welcome.png, maingame.png, home.png
    sprites/       # girl.png, door.png, dooropen.png, heart.png
    audio/         # music.mp3
  data/            # SQLite + identity + leaderboard
  services/        # REST API clients (Heart API + OpenWeather)
  ui/              # Scenes and UI widgets (Pygame)
  game.py          # Composition root + main event loop
  main.py          # Small entry wrapper
```

- **Low Coupling**
  - UI scenes depend on **interfaces and plain data objects**, not on low-level networking or SQL.  
  - The Heart and Weather clients do **not** import Pygame; they only return Python data classes.  
  - `game.py` is the composition root: it wires services into `SceneManager` once, which keeps individual scenes simple and independent.

- **High Cohesion**
  - Each module has a **single, clear responsibility**:
    - `ui/components.py` → buttons, labels, text inputs
    - `ui/scenes.py` → navigation and page layouts
    - `services/heart_api.py` → Heart Game REST integration
    - `services/weather_api.py` → OpenWeather REST integration
    - `data/storage.py` → user, password, and score persistence  
  - This makes it easier to explain and reason about each part in your video.

### 6. Event-driven programming

- Built on **Pygame’s event loop** in `game.py`:
  - The main loop calls `pygame.event.get()` and forwards events to the current scene:
    - Mouse movement / clicks → buttons and text inputs
    - Keyboard events:
      - `ENTER` on Welcome → move to Login
      - `ESC` in scenes → back navigation
      - Arrow keys in gameplay → continuous movement
      - `SPACE` near a gate → trigger Heart API puzzle
      - `ENTER` in puzzle input → submit answer
  - Each scene reacts to events via its own `handle_event()` method, which is a clear example of **event-driven design**.

### 7. What to talk about in your video

- **Software design principles**
  - Show the three-layer structure and explain low coupling / high cohesion using a few modules as examples.
- **Event-driven programming**
  - Demonstrate the main loop and how UI and gameplay are entirely driven by events.
- **Interoperability**
  - Show where the Heart API and OpenWeather API are called, and how responses are integrated into gameplay and UI.
- **Virtual identity**
  - Walk through registration, password hashing, login verification, and how scores are tied to the logged-in user.

This project is ready to be run, demonstrated, and discussed as part of your assignment video.


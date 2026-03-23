

import os
import sys

import pygame

from services.heart_api import HeartGameClient
from services.weather_api import OpenWeatherClient
from ui.scenes import SceneManager, WelcomeScene


def resource_path(relative_path: str) -> str:
    """
    Get absolute path to resource, works for dev and for PyInstaller bundle.
    """
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def load_background(
    screen_size: tuple[int, int], preferred_names: list[str]
) -> pygame.Surface:
    """
    Load and scale a background image from the assets folder.

    `preferred_names` is a list of filenames to try in order, e.g.
    ["welcome.png"] or ["main.png", "main_background.png"].
    """
    candidate_paths: list[str] = []
    for filename in preferred_names:
        candidate_paths.extend(
            [
                # Organized assets layout (preferred).
                os.path.join("assets", "backgrounds", filename),
                os.path.join("assets", "background images", filename),
                os.path.join("assets", "background_images", filename),
                os.path.join("assets", "background", filename),
                os.path.join("assets", filename),
            ]
        )

    image = None
    for rel in candidate_paths:
        full = resource_path(rel)
        if os.path.exists(full):
            image = pygame.image.load(full).convert()
            break

    if image is None:
        raise FileNotFoundError(
            f"Background image not found. Tried: {', '.join(preferred_names)} in assets."
        )

    return pygame.transform.smoothscale(image, screen_size)


def main() -> None:
    pygame.init()
    pygame.display.set_caption("Adventure Math Quest")

    # Optional background music.
    music_loaded = False
    music_muted = False
    try:
        # Requirement: Event-driven UI with optional audio.
        pygame.mixer.init()
        for name in ["music.mp3"]:
            # Organized assets layout (preferred): assets/audio/music.mp3
            candidates = [
                resource_path(os.path.join("assets", "audio", name)),
                resource_path(os.path.join("assets", name)),  # legacy fallback
            ]
            candidate = next((p for p in candidates if os.path.exists(p)), None)
            if candidate:
                pygame.mixer.music.load(candidate)
                pygame.mixer.music.set_volume(0.6)
                pygame.mixer.music.play(-1)
                music_loaded = True
                break
    except Exception:
        music_loaded = False

    screen_width, screen_height = 1024, 576
    screen = pygame.display.set_mode((screen_width, screen_height))

    clock = pygame.time.Clock()
    # Welcome / login / register / leaderboard / gameplay base background.
    welcome_background = load_background((screen_width, screen_height), ["welcome.png"])
    # Main menu + instructions background (maingame.png preferred).
    try:
        main_background = load_background(
            (screen_width, screen_height),
            ["maingame.png", "main.png", "main_background.png", "game_background.png"],
        )
    except FileNotFoundError:
        main_background = welcome_background

    # Requirement: Low Coupling / High Cohesion
    # Compose services here (once) and inject them into the UI context.
    heart_client = HeartGameClient()
    weather_client = OpenWeatherClient()

    scene_manager = SceneManager(
        initial_scene=WelcomeScene,
        screen_size=(screen_width, screen_height),
        background=welcome_background,
        main_background=main_background,
        heart_client=heart_client,
        weather_client=weather_client,
    )

    running = True
    while running:
        dt = clock.tick(60) / 1000.0

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_q and music_loaded:
                # Global mute / unmute toggle.
                music_muted = not music_muted
                if music_muted:
                    pygame.mixer.music.set_volume(0.0)
                else:
                    pygame.mixer.music.set_volume(0.6)
                scene_manager.context.music_enabled = not music_muted
            else:
                scene_manager.handle_event(event)

        scene_manager.update(dt)
        scene_manager.render(screen)

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()


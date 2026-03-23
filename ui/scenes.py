from __future__ import annotations



import io
import os
from dataclasses import dataclass
from typing import List, Optional, Tuple, Type

import pygame

from data import storage
from data.storage import LeaderboardEntry
from services.heart_api import HeartGameClient, HeartPuzzleData
from services.weather_api import OpenWeatherClient, WeatherInfo
from ui.components import Button, Label, TextInput


ScreenSize = Tuple[int, int]


@dataclass
class GameContext:
    username: Optional[str]
    heart_client: HeartGameClient
    weather_client: OpenWeatherClient
    background: pygame.Surface

    current_weather: Optional[WeatherInfo] = None
    music_enabled: bool = True


class Scene:
    def __init__(self, manager: "SceneManager") -> None:
        self.manager = manager
        self.context = manager.context
        self.screen_width, self.screen_height = manager.screen_size
        # Scenes can opt in to use the "main" background (e.g. main menu, gameplay).
        self.use_main_background: bool = False
        # Per-scene overlay strength (0..255). Higher = darker.
        self.overlay_alpha: int = 120

    def handle_event(self, event: pygame.event.Event) -> None:
        raise NotImplementedError

    def update(self, dt: float) -> None:
        raise NotImplementedError

    def render(self, surface: pygame.Surface) -> None:
        raise NotImplementedError


class SceneManager:
    def __init__(
        self,
        initial_scene: Type[Scene],
        screen_size: ScreenSize,
        background: pygame.Surface,
        main_background: Optional[pygame.Surface] = None,
        heart_client: Optional[HeartGameClient] = None,
        weather_client: Optional[OpenWeatherClient] = None,
    ) -> None:
        storage.init_schema()
        self.screen_size = screen_size
        self.background = background
        self.main_background = main_background or background
        self.context = GameContext(
            username=None,
            heart_client=heart_client or HeartGameClient(),
            weather_client=weather_client or OpenWeatherClient(),
            background=background,
        )
        self.current_scene: Scene = initial_scene(self)

    def change_scene(self, scene_cls: Type[Scene]) -> None:
        self.current_scene = scene_cls(self)

    def handle_event(self, event: pygame.event.Event) -> None:
        self.current_scene.handle_event(event)

    def update(self, dt: float) -> None:
        self.current_scene.update(dt)

    def render(self, surface: pygame.Surface) -> None:
        # Requirement: decoupled scene navigation + consistent rendering pipeline.
        # Shared background for all scenes; individual scenes can choose
        # whether to use the main in‑game background instead.
        bg = (
            self.main_background
            if getattr(self.current_scene, "use_main_background", False)
            else self.background
        )
        surface.blit(bg, (0, 0))
        # Apply a dark overlay to make UI elements pop.
        overlay_alpha = int(getattr(self.current_scene, "overlay_alpha", 120))
        if overlay_alpha > 0:
            overlay = pygame.Surface(self.screen_size, pygame.SRCALPHA)
            overlay.fill((0, 0, 0, max(0, min(255, overlay_alpha))))
            surface.blit(overlay, (0, 0))
        self.current_scene.render(surface)


def _wrap_text(font: pygame.font.Font, text: str, max_width: int) -> List[str]:
    """
    Simple word-wrap for pygame-rendered text.

    Returns a list of lines that each fit within `max_width`.
    """
    if not text:
        return [""]
    words = text.split(" ")
    lines: List[str] = []
    current = ""
    for w in words:
        trial = (current + " " + w).strip() if current else w
        if font.size(trial)[0] <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            # If a single word is longer than the width, force it onto its own line.
            current = w
    if current:
        lines.append(current)
    return lines


def _draw_heart(surface: pygame.Surface, center: Tuple[int, int], size: int) -> None:
    """
    Draw a simple heart shape (no font dependency).
    """
    x, y = center
    r = max(2, size // 3)
    color = (255, 90, 90)
    # Two circles
    pygame.draw.circle(surface, color, (x - r, y - r // 2), r)
    pygame.draw.circle(surface, color, (x + r, y - r // 2), r)
    # Triangle bottom
    points = [(x - 2 * r, y), (x + 2 * r, y), (x, y + 2 * r)]
    pygame.draw.polygon(surface, color, points)


class WelcomeScene(Scene):
    def __init__(self, manager: SceneManager) -> None:
        super().__init__(manager)
        self.title_font = pygame.font.SysFont("arial", 64, bold=True)
        self.subtitle_font = pygame.font.SysFont("arial", 28)
        self.button_font = pygame.font.SysFont("arial", 30, bold=True)

        center_x = self.screen_width // 2
        center_y = self.screen_height // 2

        button_rect = pygame.Rect(0, 0, 260, 60)
        button_rect.center = (center_x, center_y + 80)

        self.start_button = Button(
            rect=button_rect,
            text="Start Adventure",
            font=self.button_font,
            bg_color=(0, 123, 255),
            hover_color=(0, 150, 255),
            on_click=self._go_to_login,
        )

    def _go_to_login(self) -> None:
        self.manager.change_scene(LoginScene)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
            self._go_to_login()
        self.start_button.handle_event(event)

    def update(self, dt: float) -> None:
        return

    def render(self, surface: pygame.Surface) -> None:
       
        
        self.start_button.draw(surface)


class LoginScene(Scene):
    def __init__(self, manager: SceneManager) -> None:
        super().__init__(manager)
        # Use maingame background for a consistent feel.
        self.use_main_background = True
        self.title_font = pygame.font.SysFont("arial", 48, bold=True)
        self.text_font = pygame.font.SysFont("arial", 26)
        self.message: str = ""

        form_width = 420
        form_height = 260
        self.form_rect = pygame.Rect(
            (self.screen_width - form_width) // 2,
            (self.screen_height - form_height) // 2,
            form_width,
            form_height,
        )

        input_width = form_width - 80
        input_height = 40

        username_rect = pygame.Rect(
            self.form_rect.x + 40,
            self.form_rect.y + 70,
            input_width,
            input_height,
        )
        password_rect = pygame.Rect(
            self.form_rect.x + 40,
            self.form_rect.y + 130,
            input_width,
            input_height,
        )

        self.username_input = TextInput(
            rect=username_rect,
            font=self.text_font,
            placeholder="Username",
            bg_color=(10, 20, 55),
        )
        self.password_input = TextInput(
            rect=password_rect,
            font=self.text_font,
            placeholder="Password",
            bg_color=(10, 20, 55),
            is_password=True,
        )

        button_width = 140
        button_height = 44

        login_rect = pygame.Rect(
            self.form_rect.x + 40,
            self.form_rect.bottom - button_height - 20,
            button_width,
            button_height,
        )
        register_rect = pygame.Rect(
            self.form_rect.right - button_width - 40,
            self.form_rect.bottom - button_height - 20,
            button_width,
            button_height,
        )

        self.login_button = Button(
            rect=login_rect,
            text="Login",
            font=self.text_font,
            bg_color=(0, 153, 102),
            hover_color=(0, 180, 120),
            on_click=self._attempt_login,
        )

        self.register_button = Button(
            rect=register_rect,
            text="Register",
            font=self.text_font,
            bg_color=(0, 102, 204),
            hover_color=(0, 130, 230),
            on_click=self._go_to_register,
        )

    def _attempt_login(self) -> None:
        username = self.username_input.value.strip()
        password = self.password_input.value
        if not username or not password:
            self.message = "Please enter both username and password."
            return

        ok, msg = storage.verify_login(username, password)
        self.message = msg
        if ok:
            self.context.username = username
            # Preload weather for the user if available.
            city = storage.get_user_city(username)
            if city:
                self.context.current_weather = self.context.weather_client.fetch_weather_for_city(
                    city
                )
            self.manager.change_scene(MainMenuScene)

    def _go_to_register(self) -> None:
        self.manager.change_scene(RegisterScene)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.manager.change_scene(WelcomeScene)
            return
        self.username_input.handle_event(event)
        self.password_input.handle_event(event)
        self.login_button.handle_event(event)
        self.register_button.handle_event(event)

    def update(self, dt: float) -> None:
        return

    def render(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, (5, 10, 40), self.form_rect, border_radius=18)
        pygame.draw.rect(surface, (0, 140, 255), self.form_rect, width=3, border_radius=18)

        title = self.title_font.render("Player Login", True, (255, 255, 255))
        title_rect = title.get_rect(midtop=(self.form_rect.centerx, self.form_rect.y + 15))
        surface.blit(title, title_rect)

        self.username_input.draw(surface)
        self.password_input.draw(surface)
        self.login_button.draw(surface)
        self.register_button.draw(surface)

        if self.message:
            msg_surf = self.text_font.render(self.message, True, (255, 200, 200))
            msg_rect = msg_surf.get_rect(
                center=(self.form_rect.centerx, self.form_rect.y + 48)
            )
            surface.blit(msg_surf, msg_rect)


class RegisterScene(Scene):
    def __init__(self, manager: SceneManager) -> None:
        super().__init__(manager)
        # Use maingame background and a slightly lighter overlay.
        self.use_main_background = True
        self.overlay_alpha = 90
        self.title_font = pygame.font.SysFont("arial", 48, bold=True)
        self.text_font = pygame.font.SysFont("arial", 24)
        self.message: str = ""

        form_width = 460
        form_height = 320
        self.form_rect = pygame.Rect(
            (self.screen_width - form_width) // 2,
            (self.screen_height - form_height) // 2,
            form_width,
            form_height,
        )

        input_width = form_width - 80
        input_height = 38

        y_start = self.form_rect.y + 70
        gap = 60

        self.username_input = TextInput(
            rect=pygame.Rect(self.form_rect.x + 40, y_start, input_width, input_height),
            font=self.text_font,
            placeholder="Choose a username",
            bg_color=(10, 20, 55),
        )
        self.password_input = TextInput(
            rect=pygame.Rect(
                self.form_rect.x + 40, y_start + gap, input_width, input_height
            ),
            font=self.text_font,
            placeholder="Choose a password",
            bg_color=(10, 20, 55),
            is_password=True,
        )
        self.city_input = TextInput(
            rect=pygame.Rect(
                self.form_rect.x + 40, y_start + 2 * gap, input_width, input_height
            ),
            font=self.text_font,
            placeholder="City (for weather theme, optional)",
            bg_color=(10, 20, 55),
        )

        button_width = 150
        button_height = 44
        register_rect = pygame.Rect(
            self.form_rect.x + 40,
            self.form_rect.bottom - button_height - 20,
            button_width,
            button_height,
        )
        back_rect = pygame.Rect(
            self.form_rect.right - button_width - 40,
            self.form_rect.bottom - button_height - 20,
            button_width,
            button_height,
        )

        self.register_button = Button(
            rect=register_rect,
            text="Create Account",
            font=self.text_font,
            bg_color=(0, 153, 102),
            hover_color=(0, 180, 120),
            on_click=self._attempt_register,
        )
        self.back_button = Button(
            rect=back_rect,
            text="Back to Login",
            font=self.text_font,
            bg_color=(128, 128, 128),
            hover_color=(150, 150, 150),
            on_click=self._back_to_login,
        )

    def _attempt_register(self) -> None:
        username = self.username_input.value.strip()
        password = self.password_input.value
        city = self.city_input.value.strip()

        if not username or not password:
            self.message = "Username and password are required."
            return

        ok, msg = storage.create_user(username, password, city)
        self.message = msg
        if ok:
            self.manager.change_scene(LoginScene)

    def _back_to_login(self) -> None:
        self.manager.change_scene(LoginScene)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.manager.change_scene(LoginScene)
            return
        self.username_input.handle_event(event)
        self.password_input.handle_event(event)
        self.city_input.handle_event(event)
        self.register_button.handle_event(event)
        self.back_button.handle_event(event)

    def update(self, dt: float) -> None:
        return

    def render(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, (5, 10, 40), self.form_rect, border_radius=18)
        pygame.draw.rect(surface, (0, 180, 140), self.form_rect, width=3, border_radius=18)

        title = self.title_font.render("Create Your Adventurer", True, (255, 255, 255))
        title_rect = title.get_rect(midtop=(self.form_rect.centerx, self.form_rect.y + 15))
        surface.blit(title, title_rect)

        self.username_input.draw(surface)
        self.password_input.draw(surface)
        self.city_input.draw(surface)
        self.register_button.draw(surface)
        self.back_button.draw(surface)

        if self.message:
            msg_surf = self.text_font.render(self.message, True, (255, 220, 220))
            msg_rect = msg_surf.get_rect(
                center=(self.form_rect.centerx, self.form_rect.y + 56)
            )
            surface.blit(msg_surf, msg_rect)


class MainMenuScene(Scene):
    # Fixed layout: title + buttons only in panel; user/weather in bottom bar.
    _MENU_WIDTH = 420
    _MENU_HEIGHT = 400
    _PAD_H = 40
    _TITLE_Y = 18
    _BUTTON_START_Y = 88
    _BUTTON_HEIGHT = 46
    _BUTTON_GAP = 54
    _BOTTOM_BAR_HEIGHT = 52

    def __init__(self, manager: SceneManager) -> None:
        super().__init__(manager)
        self.use_main_background = True
        self.overlay_alpha = 140
        self.title_font = pygame.font.SysFont("arial", 52, bold=True)
        self.menu_font = pygame.font.SysFont("arial", 28)
        self.small_font = pygame.font.SysFont("arial", 20)

        self.buttons: List[Button] = []
        self._weather_refresh_cooldown_s = 0.0
        self._weather_status_text = ""
        self._user_city = ""

        self.menu_rect = pygame.Rect(
            (self.screen_width - self._MENU_WIDTH) // 2,
            (self.screen_height - self._MENU_HEIGHT) // 2,
            self._MENU_WIDTH,
            self._MENU_HEIGHT,
        )

        button_width = self._MENU_WIDTH - 2 * self._PAD_H
        x = self.menu_rect.x + self._PAD_H
        y = self.menu_rect.y + self._BUTTON_START_Y

        def add_button(text: str, callback) -> None:
            nonlocal y
            rect = pygame.Rect(x, y, button_width, self._BUTTON_HEIGHT)
            self.buttons.append(
                Button(
                    rect=rect,
                    text=text,
                    font=self.menu_font,
                    bg_color=(0, 102, 204),
                    hover_color=(0, 140, 255),
                    on_click=callback,
                )
            )
            y += self._BUTTON_GAP

        add_button("Start Adventure", lambda: self.manager.change_scene(GameplayScene))
        add_button("Instructions", lambda: self.manager.change_scene(InstructionsScene))
        add_button("Settings", lambda: self.manager.change_scene(SettingsScene))
        add_button("Leaderboard", lambda: self.manager.change_scene(LeaderboardScene))
        add_button("Logout", self._logout)

        # Preload weather (again) from menu for reliability.
        self._refresh_weather(force=True)

    def _refresh_weather(self, force: bool = False) -> None:
        # Requirement: Interoperability (OpenWeather REST API) shown in UI.
        username = self.context.username
        if not username:
            self._weather_status_text = ""
            return

        self._user_city = storage.get_user_city(username).strip()

        if not self.context.weather_client.is_configured():
            self._weather_status_text = "Weather: disabled (set OPENWEATHER_API_KEY)."
            return

        if not self._user_city:
            self._weather_status_text = "Weather: add a city in Register to enable."
            return

        if self.context.current_weather is not None and not force:
            return

        info = self.context.weather_client.fetch_weather_for_city(self._user_city)
        if info is None:
            err = getattr(self.context.weather_client, "last_error", "").strip()
            self._weather_status_text = f"Weather: unavailable. {err}" if err else "Weather: unavailable."
            return

        self.context.current_weather = info
        self._weather_status_text = ""

    def _logout(self) -> None:
        self.context.username = None
        self.manager.change_scene(LoginScene)

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self._logout()
            return
        for b in self.buttons:
            b.handle_event(event)

    def update(self, dt: float) -> None:
        self._weather_refresh_cooldown_s -= dt
        if self._weather_refresh_cooldown_s <= 0:
            self._weather_refresh_cooldown_s = 10.0
            self._refresh_weather(force=False)
        return

    def render(self, surface: pygame.Surface) -> None:
        # Soft shadow behind the panel.
        shadow_rect = self.menu_rect.move(0, 6)
        shadow_surf = pygame.Surface(shadow_rect.size, pygame.SRCALPHA)
        shadow_surf.fill((0, 0, 0, 130))
        surface.blit(shadow_surf, shadow_rect.topleft)

        # Main card.
        pygame.draw.rect(surface, (5, 10, 40), self.menu_rect, border_radius=22)
        pygame.draw.rect(surface, (0, 160, 255), self.menu_rect, width=3, border_radius=22)

        # 1. Title
        title = self.title_font.render("Main Menu", True, (255, 255, 255))
        title_rect = title.get_rect(
            midtop=(self.menu_rect.centerx, self.menu_rect.y + self._TITLE_Y)
        )
        surface.blit(title, title_rect)

        # 2. Buttons
        for b in self.buttons:
            b.draw(surface)

        # Requirement: Main Menu UI clarity.
        # Bottom bar holds user identity + weather status so it never overlaps buttons.
        bar_rect = pygame.Rect(
            0,
            self.screen_height - self._BOTTOM_BAR_HEIGHT,
            self.screen_width,
            self._BOTTOM_BAR_HEIGHT,
        )
        bar_bg = pygame.Surface(bar_rect.size, pygame.SRCALPHA)
        bar_bg.fill((15, 25, 55, 220))
        surface.blit(bar_bg, bar_rect.topleft)
        pygame.draw.line(
            surface,
            (0, 140, 255),
            (0, bar_rect.top),
            (self.screen_width, bar_rect.top),
            2,
        )
        pad = 20
        username = self.context.username or "Guest"
        user_text = self.small_font.render(
            f"Logged in as: {username}", True, (230, 230, 230)
        )
        surface.blit(user_text, (pad, bar_rect.y + 8))
        weather = self.context.current_weather
        if weather:
            w_text = self.small_font.render(
                f"Weather in {weather.city}: {weather.description}, {weather.temperature_c:.1f}°C",
                True,
                (230, 230, 230),
            )
        else:
            hint_text = self._weather_status_text or "Tip: Add your city in Register to enable weather."
            w_text = self.small_font.render(hint_text, True, (200, 200, 200))
        surface.blit(w_text, (pad, bar_rect.y + 28))


class InstructionsScene(Scene):
    def __init__(self, manager: SceneManager) -> None:
        super().__init__(manager)
        # Use the same background as the main menu (maingame.png).
        self.use_main_background = True
        self.overlay_alpha = 110
        self.title_font = pygame.font.SysFont("arial", 48, bold=True)
        self.body_font = pygame.font.SysFont("arial", 24)
        self.small_font = pygame.font.SysFont("arial", 20)

        padding = 36
        self.panel_rect = pygame.Rect(
            padding,
            padding,
            self.screen_width - 2 * padding,
            self.screen_height - 2 * padding,
        )
        # Inner content area (everything except title and bottom button row).
        self.content_rect = pygame.Rect(
            self.panel_rect.x + 26,
            self.panel_rect.y + 86,
            self.panel_rect.width - 52,
            self.panel_rect.height - 86 - 76,
        )
        self.scroll_y = 0
        self._content_height = 0

        self.back_button = Button(
            rect=pygame.Rect(
                self.panel_rect.x + 26,
                self.panel_rect.bottom - 56,
                170,
                40,
            ),
            text="Back to Menu",
            font=self.body_font,
            bg_color=(128, 128, 128),
            hover_color=(150, 150, 150),
            on_click=lambda: self.manager.change_scene(MainMenuScene),
        )

        # Compose content as paragraphs and bullet points, then wrap at runtime.
        # Only show concise "How to Play" instructions for players.
        self._raw_sections: List[Tuple[str, List[str]]] = [
            (
                "How to Play",
                [
                    "Use the arrow keys to move your character.",
                    "Walk up to a glowing gate and press SPACE to open a puzzle.",
                    "Look carefully at the Heart Game puzzle image.",
                    "Type the missing number and press ENTER to submit.",
                    "Solve puzzles to unlock all gates and increase your score.",
                    "Wrong answers cost a life; when you lose all lives, the run ends.",
                    "Press ESC at any time to pause and return to the main menu.",
                ],
            ),
        ]
        self._render_lines: List[Tuple[str, int, pygame.font.Font, Tuple[int, int, int]]] = []
        self._rebuild_wrapped_lines()

    def _rebuild_wrapped_lines(self) -> None:
        """
        Prepare wrapped lines based on the current content width.
        Stored as tuples: (text, indent_px, font, color).
        """
        self._render_lines.clear()
        max_width = self.content_rect.width
        header_color = (255, 255, 255)
        body_color = (230, 230, 230)
        bullet_color = (230, 230, 230)

        for header, bullets in self._raw_sections:
            for ln in _wrap_text(self.body_font, header, max_width):
                self._render_lines.append((ln, 0, self.body_font, header_color))
            # spacing after header
            self._render_lines.append(("", 0, self.small_font, body_color))

            for b in bullets:
                wrapped = _wrap_text(self.small_font, b, max_width - 26)
                for i, ln in enumerate(wrapped):
                    prefix = "• " if i == 0 else "  "
                    self._render_lines.append((prefix + ln, 18, self.small_font, bullet_color))
                self._render_lines.append(("", 0, self.small_font, body_color))

            # extra spacing between sections
            self._render_lines.append(("", 0, self.small_font, body_color))

        # Estimate content height for scrolling.
        line_height = self.small_font.get_linesize()
        header_height = self.body_font.get_linesize()
        height = 0
        for text, _, font, _ in self._render_lines:
            if not text:
                height += int(line_height * 0.6)
            else:
                height += font.get_linesize()
        self._content_height = height
        self.scroll_y = 0

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.manager.change_scene(MainMenuScene)
            return
        if event.type == pygame.MOUSEWHEEL:
            self.scroll_y -= event.y * 28
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_UP:
                self.scroll_y -= 28
            elif event.key == pygame.K_DOWN:
                self.scroll_y += 28
        self.back_button.handle_event(event)

    def update(self, dt: float) -> None:
        # Clamp scroll to content bounds.
        max_scroll = max(0, self._content_height - self.content_rect.height)
        if self.scroll_y < 0:
            self.scroll_y = 0
        if self.scroll_y > max_scroll:
            self.scroll_y = max_scroll
        return

    def render(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, (15, 15, 45), self.panel_rect, border_radius=16)
        pygame.draw.rect(surface, (0, 102, 204), self.panel_rect, width=2, border_radius=16)

        title = self.title_font.render("Instructions", True, (255, 255, 255))
        title_rect = title.get_rect(midtop=(self.panel_rect.centerx, self.panel_rect.y + 18))
        surface.blit(title, title_rect)

        # Render wrapped/scrolled content inside a clipped region.
        clip_rect = self.content_rect.copy()
        surface.set_clip(clip_rect)
        y = self.content_rect.y - self.scroll_y
        for text, indent, font, color in self._render_lines:
            if not text:
                y += int(self.small_font.get_linesize() * 0.6)
                continue
            text_surf = font.render(text, True, color)
            surface.blit(text_surf, (self.content_rect.x + indent, y))
            y += font.get_linesize()
        surface.set_clip(None)

        # Scroll hint (only if needed).
        if self._content_height > self.content_rect.height:
            hint = self.small_font.render("Scroll: mouse wheel / ↑ ↓", True, (200, 200, 200))
            surface.blit(hint, (self.panel_rect.right - hint.get_width() - 26, self.panel_rect.bottom - 50))

        self.back_button.draw(surface)


class LeaderboardScene(Scene):
    def __init__(self, manager: SceneManager) -> None:
        super().__init__(manager)
        self.title_font = pygame.font.SysFont("arial", 48, bold=True)
        self.row_font = pygame.font.SysFont("arial", 24)
        self.entries: List[LeaderboardEntry] = storage.get_top_scores(10)

        self.back_button = Button(
            rect=pygame.Rect(40, self.screen_height - 80, 160, 44),
            text="Back to Menu",
            font=self.row_font,
            bg_color=(128, 128, 128),
            hover_color=(150, 150, 150),
            on_click=lambda: self.manager.change_scene(MainMenuScene),
        )

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.manager.change_scene(MainMenuScene)
            return
        self.back_button.handle_event(event)

    def update(self, dt: float) -> None:
        return

    def render(self, surface: pygame.Surface) -> None:
        panel_width = 640
        panel_height = 400
        panel_rect = pygame.Rect(
            (self.screen_width - panel_width) // 2,
            (self.screen_height - panel_height) // 2,
            panel_width,
            panel_height,
        )

        pygame.draw.rect(surface, (15, 15, 45), panel_rect, border_radius=16)
        pygame.draw.rect(surface, (200, 170, 0), panel_rect, width=2, border_radius=16)

        title = self.title_font.render("Leaderboard", True, (255, 215, 0))
        title_rect = title.get_rect(midtop=(panel_rect.centerx, panel_rect.y + 16))
        surface.blit(title, title_rect)

        y = title_rect.bottom + 16
        header = self.row_font.render("#  Player        Score", True, (240, 240, 240))
        surface.blit(header, (panel_rect.x + 30, y))
        y += 32

        if not self.entries:
            text = self.row_font.render(
                "No scores yet. Be the first adventurer!", True, (220, 220, 220)
            )
            surface.blit(text, (panel_rect.x + 30, y + 12))
        else:
            for idx, entry in enumerate(self.entries, start=1):
                line = f"{idx:>2}. {entry.username:<12} {entry.score:>5}"
                text = self.row_font.render(line, True, (230, 230, 230))
                surface.blit(text, (panel_rect.x + 30, y))
                y += 28

        self.back_button.draw(surface)


class SettingsScene(Scene):
    def __init__(self, manager: SceneManager) -> None:
        super().__init__(manager)
        self.use_main_background = True
        self.overlay_alpha = 110
        self.title_font = pygame.font.SysFont("arial", 48, bold=True)
        self.body_font = pygame.font.SysFont("arial", 26)
        self.small_font = pygame.font.SysFont("arial", 20)

        panel_width = 420
        panel_height = 260
        self.panel_rect = pygame.Rect(
            (self.screen_width - panel_width) // 2,
            (self.screen_height - panel_height) // 2,
            panel_width,
            panel_height,
        )

        button_width = panel_width - 80
        button_height = 50
        x = self.panel_rect.x + 40
        y = self.panel_rect.y + 100

        self.music_button = Button(
            rect=pygame.Rect(x, y, button_width, button_height),
            text=self._music_label(),
            font=self.body_font,
            bg_color=(0, 102, 204),
            hover_color=(0, 140, 255),
            on_click=self._toggle_music,
        )
        self.back_button = Button(
            rect=pygame.Rect(x, y + 70, button_width, button_height),
            text="Back to Menu",
            font=self.body_font,
            bg_color=(128, 128, 128),
            hover_color=(150, 150, 150),
            on_click=lambda: self.manager.change_scene(MainMenuScene),
        )

        self.music_available = pygame.mixer.get_init() is not None

    def _music_label(self) -> str:
        if not pygame.mixer.get_init():
            return "Music: Not available"
        return "Music: On" if self.context.music_enabled else "Music: Off"

    def _toggle_music(self) -> None:
        if not pygame.mixer.get_init():
            return
        self.context.music_enabled = not self.context.music_enabled
        pygame.mixer.music.set_volume(0.0 if not self.context.music_enabled else 0.6)
        self.music_button.text = self._music_label()

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.manager.change_scene(MainMenuScene)
            return
        self.music_button.handle_event(event)
        self.back_button.handle_event(event)

    def update(self, dt: float) -> None:
        return

    def render(self, surface: pygame.Surface) -> None:
        # Soft shadow for depth.
        shadow_rect = self.panel_rect.move(0, 6)
        shadow_surf = pygame.Surface(shadow_rect.size, pygame.SRCALPHA)
        shadow_surf.fill((0, 0, 0, 130))
        surface.blit(shadow_surf, shadow_rect.topleft)

        pygame.draw.rect(surface, (5, 10, 40), self.panel_rect, border_radius=20)
        pygame.draw.rect(surface, (0, 150, 255), self.panel_rect, width=3, border_radius=20)

        title = self.title_font.render("Settings", True, (255, 255, 255))
        title_rect = title.get_rect(midtop=(self.panel_rect.centerx, self.panel_rect.y + 18))
        surface.blit(title, title_rect)

        hint = self.small_font.render("Tip: Press Q to mute/unmute in-game.", True, (210, 210, 210))
        hint_rect = hint.get_rect(midtop=(self.panel_rect.centerx, title_rect.bottom + 6))
        surface.blit(hint, hint_rect)

        self.music_button.draw(surface)
        self.back_button.draw(surface)

        

class GameplayScene(Scene):
    def __init__(self, manager: SceneManager) -> None:
        super().__init__(manager)
        # Use maingame.png as the gameplay background.
        self.use_main_background = True
        self.overlay_alpha = 15
        self.title_font = pygame.font.SysFont("arial", 32, bold=True)
        self.ui_font = pygame.font.SysFont("arial", 22)
        self.hud_font = pygame.font.SysFont("arial", 20, bold=True)

        # Simple platform-style layout: player can move left/right and up/down in a corridor.
        # Make the girl character a little larger and clearly aligned with door bases.
        self.player_rect = pygame.Rect(80, self.screen_height - 150, 64, 96)
        self.player_speed = 260
        self.player_image: Optional[pygame.Surface] = None

        # Gates and progression state (generated per level).
        self.level = 1
        self.gates: List[pygame.Rect] = []
        self.open_gates: List[bool] = []

        # Optional door sprite loaded from assets/door.png (or similar).
        self.door_image: Optional[pygame.Surface] = None
        self.door_open_image: Optional[pygame.Surface] = None
        self._load_door_image()
        self._load_door_open_image()

        # Optional girl sprite used for the player instead of a blue box.
        self._load_player_image()

        self.score = 0
        self.lives = 3
        self.current_gate_index: Optional[int] = None
        self.elapsed_seconds = 0.0

        # Puzzle UI.
        self.active_puzzle: Optional[HeartPuzzleData] = None
        self.puzzle_surface: Optional[pygame.Surface] = None
        self.puzzle_input = TextInput(
            rect=pygame.Rect(
                self.screen_width // 2 - 120, self.screen_height // 2 + 60, 240, 40
            ),
            font=self.ui_font,
            placeholder=" Enter the number",
            bg_color=(20, 20, 40),
        )
        self.feedback_message: str = ""
        self.level_complete: bool = False
        # When set, show "Level N Completed" overlay and wait for key before next level.
        self._level_just_completed: Optional[int] = None

        # In‑game UI buttons: Back to menu and Hold/Resume.
        button_w = 110
        button_h = 36
        top_y = 18
        self.back_button = Button(
            rect=pygame.Rect(self.screen_width - 2 * button_w - 24, top_y, button_w, button_h),
            text="Back",
            font=self.ui_font,
            bg_color=(128, 128, 128),
            hover_color=(150, 150, 150),
            on_click=self._back_to_menu,
        )
        self.hold_button = Button(
            rect=pygame.Rect(self.screen_width - button_w - 12, top_y, button_w, button_h),
            text="Hold",
            font=self.ui_font,
            bg_color=(200, 150, 40),
            hover_color=(230, 180, 60),
            on_click=self._toggle_pause,
        )

        # Gameplay pause flag (toggled by the Hold button).
        self.paused: bool = False

        self._generate_level(self.level)

    def _back_to_menu(self) -> None:
        username = self.context.username or "Guest"
        if self.score > 0:
            storage.record_score(username, self.score)
        self.manager.change_scene(MainMenuScene)

    def _toggle_pause(self) -> None:
        # Requirement: Hold button pauses gameplay (movement + timer) without leaving the scene.
        # Toggle paused state; button text reflects current mode.
        self.paused = not self.paused
        self.hold_button.text = "Resume" if self.paused else "Hold"

    def _load_door_image(self) -> None:
        """
        Try to load a door sprite from a few common asset locations.
        If none are found, the game falls back to coloured rectangles.
        """
        base_dir = os.path.dirname(os.path.dirname(__file__))
        candidate_paths = [
            # Organized assets layout (preferred).
            os.path.join(base_dir, "assets", "sprites", "doors.png"),
            os.path.join(base_dir, "assets", "sprites", "door.png"),
            # Legacy fallbacks.
            os.path.join(base_dir, "assets", "doors.png"),
            os.path.join(base_dir, "assets", "door.png"),
            os.path.join(base_dir, "assets", "images", "doors.png"),
            os.path.join(base_dir, "assets", "images", "door.png"),
            os.path.join(base_dir, "assets", "background images", "doors.png"),
            os.path.join(base_dir, "assets", "background images", "door.png"),
            os.path.join(base_dir, "assets", "background_images", "doors.png"),
            os.path.join(base_dir, "assets", "background_images", "door.png"),
        ]
        for path in candidate_paths:
            if os.path.exists(path):
                image = pygame.image.load(path).convert_alpha()
                # Scale roughly to gate size while keeping aspect ratio.
                # Slightly larger so doors feel more imposing than the player.
                target_height = 180
                scale = target_height / image.get_height()
                new_size = (
                    int(image.get_width() * scale),
                    int(image.get_height() * scale),
                )
                self.door_image = pygame.transform.smoothscale(image, new_size)
                break

    def _load_door_open_image(self) -> None:
        """
        Load dooropen.png and scale it to the same size as the door image.
        """
        base_dir = os.path.dirname(os.path.dirname(__file__))
        candidate_paths = [
            # Organized assets layout (preferred).
            os.path.join(base_dir, "assets", "sprites", "dooropen.png"),
            # Legacy fallbacks.
            os.path.join(base_dir, "assets", "dooropen.png"),
            os.path.join(base_dir, "assets", "images", "dooropen.png"),
            os.path.join(base_dir, "assets", "background images", "dooropen.png"),
            os.path.join(base_dir, "assets", "background_images", "dooropen.png"),
        ]
        for path in candidate_paths:
            if os.path.exists(path):
                image = pygame.image.load(path).convert_alpha()
                if self.door_image is not None:
                    image = pygame.transform.smoothscale(image, self.door_image.get_size())
                else:
                    target_height = 180
                    scale = target_height / image.get_height()
                    new_size = (
                        int(image.get_width() * scale),
                        int(image.get_height() * scale),
                    )
                    image = pygame.transform.smoothscale(image, new_size)
                self.door_open_image = image
                break

    def _load_player_image(self) -> None:
        """
        Load girl.png and scale it to the player rectangle size.
        """
        base_dir = os.path.dirname(os.path.dirname(__file__))
        candidate_paths = [
            # Organized assets layout (preferred).
            os.path.join(base_dir, "assets", "sprites", "girl.png"),
            # Legacy fallbacks.
            os.path.join(base_dir, "assets", "girl.png"),
            os.path.join(base_dir, "assets", "images", "girl.png"),
            os.path.join(base_dir, "assets", "characters", "girl.png"),
        ]
        for path in candidate_paths:
            if os.path.exists(path):
                image = pygame.image.load(path).convert_alpha()
                self.player_image = pygame.transform.smoothscale(
                    image,
                    (self.player_rect.width, self.player_rect.height),
                )
                break

    def _generate_level(self, level: int) -> None:
        """
        Configure gates for the current level. Each new level adds one more door,
        spaced evenly across the corridor.
        """
        base_doors = 3
        door_count = base_doors + max(0, level - 1)
        # Make the gate collision zones slightly bigger to match the
        # enlarged door sprites.
        gate_width = 40
        gate_height = 120
        corridor_y = self.screen_height - 130

        self.gates = []
        spacing = self.screen_width // (door_count + 1)
        for i in range(door_count):
            x_center = spacing * (i + 1)
            rect = pygame.Rect(0, 0, gate_width, gate_height)
            rect.midbottom = (x_center, corridor_y + gate_height)
            self.gates.append(rect)

        self.open_gates = [False] * door_count

    def _fetch_puzzle(self) -> None:
        try:
            # Requirement: interoperability with Heart Game REST API(LOW COUPLING)
            # (network call lives in `services/heart_api.py`; UI only consumes the data).
            puzzle = self.context.heart_client.fetch_puzzle()
            self.active_puzzle = puzzle
            self.puzzle_input._value = ""
            self.feedback_message = ""

            bytes_io = io.BytesIO(puzzle.image_bytes)
            image = pygame.image.load(bytes_io).convert_alpha()
            max_width = 420
            max_height = 260
            scale = min(
                max_width / image.get_width(), max_height / image.get_height(), 1.0
            )
            new_size = (
                int(image.get_width() * scale),
                int(image.get_height() * scale),
            )
            self.puzzle_surface = pygame.transform.smoothscale(image, new_size)
        except Exception:
            self.active_puzzle = None
            self.puzzle_surface = None
            self.feedback_message = "Failed to load puzzle. Check your connection."

    def _interact_with_gate(self) -> None:
        if self.active_puzzle is not None:
            return
        for idx, gate in enumerate(self.gates):
            if self.open_gates[idx]:
                continue
            # Requirement: UX — use a slightly larger "interaction zone" so the player can
            # stand just in front of the door and still trigger the puzzle
            # without needing to overlap the solid collision area.
            interaction_rect = gate.inflate(40, 20)
            if self.player_rect.colliderect(interaction_rect):
                self.current_gate_index = idx
                self._fetch_puzzle()
                break

    def _submit_answer(self) -> None:
        if self.active_puzzle is None:
            return

        user_answer = self.puzzle_input.value.strip()
        if not user_answer.isdigit():
            self.feedback_message = "Please enter a number."
            return

        if int(user_answer) == self.active_puzzle.solution:
            self.feedback_message = "Correct! Gate unlocked."
            self.score += 100
            if self.current_gate_index is not None:
                self.open_gates[self.current_gate_index] = True
            self.active_puzzle = None
            self.puzzle_surface = None
            self.current_gate_index = None

            if all(self.open_gates) and not self.level_complete:
                # Requirement: Level completion feedback + leaderboard persistence.
                # Show "Level N Completed" screen and record score to leaderboard.
                self._level_just_completed = self.level
                username = self.context.username or "Guest"
                storage.record_score(username, self.score)
        else:
            self.feedback_message = "Incorrect. Try again."
            self.lives -= 1
            if self.lives <= 0:
                self.feedback_message = "No lives left. Level failed."
                self.level_complete = True
                username = self.context.username or "Guest"
                storage.record_score(username, self.score)

    def _advance_to_next_level(self) -> None:
        """Called after the player dismisses the "Level N Completed" screen."""
        if self._level_just_completed is None:
            return
        self._level_just_completed = None
        self.level += 1
        self._generate_level(self.level)
        # Reset girl to the enlarged starting rectangle for the new level.
        self.player_rect = pygame.Rect(80, self.screen_height - 150, 64, 96)
        self.score += 50 * (self.level - 1)
        self.feedback_message = ""

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.manager.change_scene(MainMenuScene)
                return
            if self._level_just_completed is not None:
                if event.key in (pygame.K_SPACE, pygame.K_RETURN):
                    self._advance_to_next_level()
                return
            if event.key == pygame.K_SPACE and not self.level_complete and not self.paused:
                self._interact_with_gate()

        # While a puzzle or level‑complete screen is showing, ignore Back/Hold clicks.
        if (
            self.active_puzzle is None
            and not self.level_complete
            and self._level_just_completed is None
        ):
            self.back_button.handle_event(event)
            self.hold_button.handle_event(event)

        if self.active_puzzle is not None and not self.level_complete and not self.paused:
            self.puzzle_input.handle_event(event)
            if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                self._submit_answer()

    def update(self, dt: float) -> None:
        if not self.level_complete and self._level_just_completed is None and not self.paused:
            self.elapsed_seconds += dt
        keys = pygame.key.get_pressed()
        if not self.level_complete and self._level_just_completed is None and not self.paused:
            dx = 0
            dy = 0
            if keys[pygame.K_LEFT]:
                dx -= self.player_speed * dt
            if keys[pygame.K_RIGHT]:
                dx += self.player_speed * dt
            if keys[pygame.K_UP]:
                dy -= self.player_speed * dt
            if keys[pygame.K_DOWN]:
                dy += self.player_speed * dt

            # Work with a temporary rect so we can resolve collisions
            # before committing movement.
            new_rect = self.player_rect.copy()
            new_rect.x += int(dx)

            # Requirement: player must stop at closed doors (cannot pass unless opened).
            # Closed gates behave like solid walls; opened gates can be passed through.
            for is_open, gate in zip(self.open_gates, self.gates):
                if is_open:
                    continue
                if new_rect.colliderect(gate):
                    if dx > 0:
                        new_rect.right = gate.left
                    elif dx < 0:
                        new_rect.left = gate.right

            new_rect.y += int(dy)
            for is_open, gate in zip(self.open_gates, self.gates):
                if is_open:
                    continue
                if new_rect.colliderect(gate):
                    if dy > 0:
                        new_rect.bottom = gate.top
                    elif dy < 0:
                        new_rect.top = gate.bottom

            # Constrain to play area (girl can move right up in front of the doors).
            margin = 40
            corridor_top = self.screen_height - 200
            corridor_bottom = self.screen_height - 40
            if new_rect.left < margin:
                new_rect.left = margin
            if new_rect.right > self.screen_width - margin:
                new_rect.right = self.screen_width - margin
            if new_rect.top < corridor_top:
                new_rect.top = corridor_top
            if new_rect.bottom > corridor_bottom:
                new_rect.bottom = corridor_bottom

            self.player_rect = new_rect

    def render(self, surface: pygame.Surface) -> None:
        # Draw the lower play area as a subtle corridor overlay on top of maingame background.
        corridor_top = self.screen_height - 200
        corridor_bottom = self.screen_height - 40
        corridor_height = corridor_bottom - corridor_top
        corridor_rect = pygame.Rect(0, corridor_top, self.screen_width, corridor_height)
        corridor_overlay = pygame.Surface((corridor_rect.width, corridor_rect.height), pygame.SRCALPHA)
        corridor_overlay.fill((0, 0, 0, 110))
        surface.blit(corridor_overlay, corridor_rect.topleft)

        # Draw gates (use door sprite if available).
        for is_open, gate in zip(self.open_gates, self.gates):
            door_sprite = None
            if is_open and self.door_open_image is not None:
                door_sprite = self.door_open_image
            elif self.door_image is not None:
                door_sprite = self.door_image

            if door_sprite is not None:
                door_rect = door_sprite.get_rect(center=gate.center)
                surface.blit(door_sprite, door_rect)
                # Small indicator light to show open/closed state.
                light_color = (0, 255, 0) if is_open else (255, 80, 0)
                pygame.draw.circle(
                    surface,
                    light_color,
                    (door_rect.right - 12, door_rect.top + 14),
                    6,
                )
            else:
                color = (0, 200, 0) if is_open else (200, 160, 0)
                pygame.draw.rect(surface, color, gate, border_radius=6)

        # Draw player (girl sprite if available, otherwise a blue box).
        if self.player_image is not None:
            img_rect = self.player_image.get_rect(center=self.player_rect.center)
            surface.blit(self.player_image, img_rect)
        else:
            pygame.draw.rect(surface, (0, 200, 255), self.player_rect, border_radius=8)

        # Heads-up display.
        hud_rect = pygame.Rect(16, 14, 280, 100)
        hud_bg = pygame.Surface((hud_rect.width, hud_rect.height), pygame.SRCALPHA)
        hud_bg.fill((10, 10, 25, 165))
        surface.blit(hud_bg, hud_rect.topleft)
        pygame.draw.rect(surface, (0, 140, 255), hud_rect, width=2, border_radius=10)

        score_surf = self.hud_font.render(f"Score: {self.score}", True, (255, 255, 255))
        surface.blit(score_surf, (hud_rect.x + 12, hud_rect.y + 10))

        level_surf = self.hud_font.render(f"Level: {self.level}", True, (200, 220, 255))
        surface.blit(level_surf, (hud_rect.x + 150, hud_rect.y + 10))

        lives_label = self.hud_font.render("Lives:", True, (255, 200, 200))
        surface.blit(lives_label, (hud_rect.x + 12, hud_rect.y + 36))
        # Draw 3 hearts (filled for remaining lives).
        base_x = hud_rect.x + 78
        base_y = hud_rect.y + 45
        for i in range(3):
            if i < max(0, self.lives):
                _draw_heart(surface, (base_x + i * 22, base_y), 12)
            else:
                # Outline for lost life.
                pygame.draw.circle(surface, (120, 120, 120), (base_x + i * 22, base_y), 6, width=2)

        total = int(self.elapsed_seconds)
        minutes = total // 60
        seconds = total % 60
        timer_surf = self.hud_font.render(
            f"Time: {minutes:02d}:{seconds:02d}", True, (230, 230, 230)
        )
        surface.blit(timer_surf, (hud_rect.x + 12, hud_rect.y + 62))

        # Place instructions just below the HUD so they never overlap it.
        hint_surf = self.ui_font.render(
            
            "Use arrow keys to move. Press SPACE at a door to open the puzzle. Press Hold to pause.",
            True,
            
            (0, 0, 0),
        )
        hint_y = hud_rect.bottom + 8
        surface.blit(
            hint_surf,
            (self.screen_width // 2 - hint_surf.get_width() // 2, hint_y),
        )

        # Draw Back / Hold buttons.
        self.back_button.draw(surface)
        self.hold_button.draw(surface)

        # Puzzle overlay.
        if self.active_puzzle is not None and self.puzzle_surface is not None:
            panel_width = 520
            panel_height = 360
            panel_rect = pygame.Rect(
                (self.screen_width - panel_width) // 2,
                (self.screen_height - panel_height) // 2,
                panel_width,
                panel_height,
            )
            pygame.draw.rect(surface, (15, 15, 45), panel_rect, border_radius=16)
            pygame.draw.rect(surface, (0, 102, 204), panel_rect, width=2, border_radius=16)

            title = self.title_font.render("Puzzle Gate", True, (255, 255, 255))
            title_rect = title.get_rect(midtop=(panel_rect.centerx, panel_rect.y + 12))
            surface.blit(title, title_rect)

            img_rect = self.puzzle_surface.get_rect(
                midtop=(panel_rect.centerx, title_rect.bottom + 10)
            )
            surface.blit(self.puzzle_surface, img_rect)

            # Clear question so the player understands what to do.
            question_text = self.ui_font.render(
                "Look at the puzzle and count the hearts ?",
                True,
                (230, 230, 230),
            )
            question_rect = question_text.get_rect(
                midtop=(panel_rect.centerx, img_rect.bottom + 12)
            )
            surface.blit(question_text, question_rect)

            instruction_text = self.ui_font.render(
                "Type your answer and press ENTER.", True, (220, 220, 220)
            )
            instruction_rect = instruction_text.get_rect(
                midtop=(panel_rect.centerx, question_rect.bottom + 4)
            )
            surface.blit(instruction_text, instruction_rect)

            # Position the answer box under the instructions.
            self.puzzle_input.rect.centerx = panel_rect.centerx
            self.puzzle_input.rect.top = instruction_rect.bottom + 8
            self.puzzle_input.draw(surface)

            if self.feedback_message:
                msg = self.ui_font.render(self.feedback_message, True, (255, 220, 220))
                msg_rect = msg.get_rect(
                    midtop=(panel_rect.centerx, self.puzzle_input.rect.bottom + 8)
                )
                surface.blit(msg, msg_rect)

        if self._level_just_completed is not None:
            overlay = pygame.Surface(self.manager.screen_size, pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 180))
            surface.blit(overlay, (0, 0))
            title_msg = self.title_font.render(
                f"Level {self._level_just_completed} Completed", True, (255, 255, 255)
            )
            title_rect = title_msg.get_rect(
                center=(self.screen_width // 2, self.screen_height // 2 - 30)
            )
            surface.blit(title_msg, title_rect)
            hint_msg = self.ui_font.render(
                "Score saved to leaderboard. Press SPACE or ENTER to continue.",
                True,
                (220, 220, 220),
            )
            hint_rect = hint_msg.get_rect(
                center=(self.screen_width // 2, self.screen_height // 2 + 20)
            )
            surface.blit(hint_msg, hint_rect)

        if self.level_complete:
            msg = (
                "Level complete! Press ESC to return to menu."
                if self.lives > 0
                else "Game over. Press ESC to return to menu."
            )
            overlay = pygame.Surface(self.manager.screen_size, pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 160))
            surface.blit(overlay, (0, 0))
            text = self.title_font.render(msg, True, (255, 255, 255))
            rect = text.get_rect(
                center=(self.screen_width // 2, self.screen_height // 2)
            )
            surface.blit(text, rect)



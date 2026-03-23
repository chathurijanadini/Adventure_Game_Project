from __future__ import annotations

import pygame
from typing import Callable, Optional, Tuple


Color = Tuple[int, int, int]


class Button:
    def __init__(
        self,
        rect: pygame.Rect,
        text: str,
        font: pygame.font.Font,
        bg_color: Color,
        hover_color: Color,
        text_color: Color = (255, 255, 255),
        on_click: Optional[Callable[[], None]] = None,
    ) -> None:
        self.rect = rect
        self.text = text
        self.font = font
        self.bg_color = bg_color
        self.hover_color = hover_color
        self.text_color = text_color
        self.on_click = on_click
        self._hovered = False

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEMOTION:
            self._hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos) and self.on_click:
                self.on_click()

    def draw(self, surface: pygame.Surface) -> None:
        color = self.hover_color if self._hovered else self.bg_color
        pygame.draw.rect(surface, color, self.rect, border_radius=10)
        text_surf = self.font.render(self.text, True, self.text_color)
        text_rect = text_surf.get_rect(center=self.rect.center)
        surface.blit(text_surf, text_rect)


class TextInput:
    def __init__(
        self,
        rect: pygame.Rect,
        font: pygame.font.Font,
        placeholder: str = "",
        text_color: Color = (255, 255, 255),
        bg_color: Color = (0, 0, 0),
        border_color_inactive: Color = (180, 180, 180),
        border_color_active: Color = (255, 255, 255),
        is_password: bool = False,
    ) -> None:
        self.rect = rect
        self.font = font
        self.placeholder = placeholder
        self.text_color = text_color
        self.bg_color = bg_color
        self.border_color_inactive = border_color_inactive
        self.border_color_active = border_color_active
        self.is_password = is_password

        self._value = ""
        self._active = False

    @property
    def value(self) -> str:
        return self._value

    def handle_event(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN:
            self._active = self.rect.collidepoint(event.pos)
        if not self._active:
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_BACKSPACE:
                self._value = self._value[:-1]
            elif event.key == pygame.K_RETURN:
                # Let parent scene decide what to do on Enter.
                pass
            else:
                if event.unicode and len(self._value) < 30:
                    self._value += event.unicode

    def draw(self, surface: pygame.Surface) -> None:
        pygame.draw.rect(surface, self.bg_color, self.rect, border_radius=6)
        border_color = (
            self.border_color_active if self._active else self.border_color_inactive
        )
        pygame.draw.rect(surface, border_color, self.rect, width=2, border_radius=6)

        display_text = self._value if self._value else self.placeholder
        if self.is_password and self._value:
            display_text = "*" * len(self._value)
        color = self.text_color if self._value else (180, 180, 180)
        text_surf = self.font.render(display_text, True, color)
        text_rect = text_surf.get_rect(midleft=(self.rect.x + 10, self.rect.centery))
        surface.blit(text_surf, text_rect)


class Label:
    def __init__(
        self,
        pos: Tuple[int, int],
        text: str,
        font: pygame.font.Font,
        color: Color = (255, 255, 255),
        anchor: str = "topleft",
    ) -> None:
        self.pos = pos
        self.text = text
        self.font = font
        self.color = color
        self.anchor = anchor

    def draw(self, surface: pygame.Surface) -> None:
        text_surf = self.font.render(self.text, True, self.color)
        rect = text_surf.get_rect()
        setattr(rect, self.anchor, self.pos)
        surface.blit(text_surf, rect)


#!/usr/bin/env python3
"""
Titus AppForge - Desktop tool to convert websites / HTML / ZIP into Android APKs.
"""

import customtkinter as ctk
from tkinter import filedialog, messagebox
import os
import sys

# Appearance
ctk.set_appearance_mode("System")  # System / Dark / Light
ctk.set_default_color_theme("blue")


class TitusAppForge(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Titus AppForge")
        self.geometry("920x680")
        self.minsize(800, 600)

        # Language (simple for now)
        self.lang = "en"  # "en" or "ml"

        self._build_ui()

    def _build_ui(self):
        # Top bar
        top = ctk.CTkFrame(self, height=60, corner_radius=0)
        top.pack(fill="x")
        top.pack_propagate(False)

        title_label = ctk.CTkLabel(
            top,
            text="Titus AppForge",
            font=ctk.CTkFont(size=22, weight="bold")
        )
        title_label.pack(side="left", padx=20, pady=12)

        # Theme toggle
        self.theme_var = ctk.StringVar(value="System")
        theme_menu = ctk.CTkOptionMenu(
            top,
            values=["System", "Dark", "Light"],
            variable=self.theme_var,
            command=self._change_theme,
            width=110
        )
        theme_menu.pack(side="right", padx=12, pady=12)

        # Language toggle
        self.lang_btn = ctk.CTkButton(
            top,
            text="മലയാളം",
            width=100,
            command=self._toggle_lang
        )
        self.lang_btn.pack(side="right", padx=6, pady=12)

        # Main content
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=20, pady=16)

        # Left column - Input
        left = ctk.CTkFrame(main)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))

        ctk.CTkLabel(left, text="Source", font=ctk.CTkFont(size=16, weight="bold")).pack(
            anchor="w", padx=16, pady=(16, 8)
        )

        # Source type
        self.source_type = ctk.StringVar(value="url")
        source_frame = ctk.CTkFrame(left, fg_color="transparent")
        source_frame.pack(fill="x", padx=16)

        ctk.CTkRadioButton(source_frame, text="Website URL", variable=self.source_type, value="url",
                           command=self._on_source_change).pack(side="left", padx=(0, 16))
        ctk.CTkRadioButton(source_frame, text="HTML / ZIP", variable=self.source_type, value="local",
                           command=self._on_source_change).pack(side="left")

        # URL entry
        self.url_frame = ctk.CTkFrame(left, fg_color="transparent")
        self.url_frame.pack(fill="x", padx=16, pady=(12, 0))

        ctk.CTkLabel(self.url_frame, text="Website URL").pack(anchor="w")
        self.url_entry = ctk.CTkEntry(self.url_frame, placeholder_text="https://example.com", height=38)
        self.url_entry.pack(fill="x", pady=(4, 0))

        # Local file
        self.local_frame = ctk.CTkFrame(left, fg_color="transparent")
        # hidden initially

        ctk.CTkLabel(self.local_frame, text="HTML file or ZIP folder").pack(anchor="w")
        local_row = ctk.CTkFrame(self.local_frame, fg_color="transparent")
        local_row.pack(fill="x", pady=(4, 0))

        self.local_path = ctk.CTkEntry(local_row, placeholder_text="Select file or folder...", height=38)
        self.local_path.pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(local_row, text="Browse", width=90, command=self._browse_local).pack(side="right")

        # App details
        ctk.CTkLabel(left, text="App Details", font=ctk.CTkFont(size=16, weight="bold")).pack(
            anchor="w", padx=16, pady=(24, 8)
        )

        details = ctk.CTkFrame(left, fg_color="transparent")
        details.pack(fill="x", padx=16)

        ctk.CTkLabel(details, text="App Name *").grid(row=0, column=0, sticky="w", pady=(0, 4))
        self.name_entry = ctk.CTkEntry(details, placeholder_text="My Website App", height=36)
        self.name_entry.grid(row=1, column=0, sticky="ew", pady=(0, 12), padx=(0, 8))

        ctk.CTkLabel(details, text="Package Name * (e.g. com.myorg.myapp)").grid(
            row=2, column=0, sticky="w", pady=(0, 4)
        )
        self.package_entry = ctk.CTkEntry(details, placeholder_text="com.example.myapp", height=36)
        self.package_entry.grid(row=3, column=0, sticky="ew", pady=(0, 12))

        details.columnconfigure(0, weight=1)

        # Color row
        color_row = ctk.CTkFrame(left, fg_color="transparent")
        color_row.pack(fill="x", padx=16, pady=(4, 0))

        ctk.CTkLabel(color_row, text="Theme Color").pack(side="left")
        self.color_entry = ctk.CTkEntry(color_row, width=110, placeholder_text="#1a73e8")
        self.color_entry.pack(side="left", padx=10)
        self.color_entry.insert(0, "#1a73e8")

        # Generate button
        self.generate_btn = ctk.CTkButton(
            left,
            text="Generate APK",
            height=46,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._generate
        )
        self.generate_btn.pack(fill="x", padx=16, pady=24)

        # Right column - Preview / Status
        right = ctk.CTkFrame(main, width=300)
        right.pack(side="right", fill="y", padx=(10, 0))
        right.pack_propagate(False)

        ctk.CTkLabel(right, text="Preview & Status", font=ctk.CTkFont(size=16, weight="bold")).pack(
            anchor="w", padx=16, pady=(16, 12)
        )

        self.status_box = ctk.CTkTextbox(right, height=380, wrap="word")
        self.status_box.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        self.status_box.insert("1.0", "Ready.\n\n1. Enter a website URL or select HTML/ZIP\n2. Set App Name and Package Name\n3. Click Generate APK\n\nThe APK will be saved next to this program.")
        self.status_box.configure(state="disabled")

    def _change_theme(self, mode):
        ctk.set_appearance_mode(mode)

    def _toggle_lang(self):
        if self.lang == "en":
            self.lang = "ml"
            self.lang_btn.configure(text="English")
            # TODO: full translation later
            messagebox.showinfo("Language", "Malayalam UI coming in next update.\nമലയാളം ഇ native soon.")
        else:
            self.lang = "en"
            self.lang_btn.configure(text="മലയാളം")

    def _on_source_change(self):
        if self.source_type.get() == "url":
            self.local_frame.pack_forget()
            self.url_frame.pack(fill="x", padx=16, pady=(12, 0))
        else:
            self.url_frame.pack_forget()
            self.local_frame.pack(fill="x", padx=16, pady=(12, 0))

    def _browse_local(self):
        path = filedialog.askopenfilename(
            title="Select HTML or ZIP",
            filetypes=[
                ("HTML / ZIP", "*.html *.htm *.zip"),
                ("All files", "*.*")
            ]
        )
        if path:
            self.local_path.delete(0, "end")
            self.local_path.insert(0, path)

    def _log(self, text):
        self.status_box.configure(state="normal")
        self.status_box.insert("end", text + "\n")
        self.status_box.see("end")
        self.status_box.configure(state="disabled")
        self.update_idletasks()

    def _generate(self):
        name = self.name_entry.get().strip()
        package = self.package_entry.get().strip()

        if not name:
            messagebox.showerror("Missing", "App Name is required.")
            return
        if not package or "." not in package:
            messagebox.showerror("Missing", "A valid Package Name is required\n(example: com.myorg.myapp)")
            return

        source = self.source_type.get()
        if source == "url":
            url = self.url_entry.get().strip()
            if not url:
                messagebox.showerror("Missing", "Please enter a website URL.")
                return
            if not url.startswith(("http://", "https://")):
                url = "https://" + url
        else:
            path = self.local_path.get().strip()
            if not path or not os.path.exists(path):
                messagebox.showerror("Missing", "Please select a valid HTML file or ZIP.")
                return

        self.status_box.configure(state="normal")
        self.status_box.delete("1.0", "end")
        self.status_box.configure(state="disabled")

        self._log("Starting generation...")
        self._log(f"App Name   : {name}")
        self._log(f"Package    : {package}")

        if source == "url":
            self._log(f"Source URL : {url}")
            self._log("\n[Note] Full APK engine is under construction.")
            self._log("Next version will produce a real signed APK using template patching (Wrappli-style).")
        else:
            self._log(f"Local file : {path}")
            self._log("\nLocal HTML/ZIP support is prepared.")

        self._log("\n---")
        self._log("Scaffold is ready. Core APK generation engine coming next.")


def main():
    app = TitusAppForge()
    app.mainloop()


if __name__ == "__main__":
    main()

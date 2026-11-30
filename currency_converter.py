import threading
from datetime import datetime
import requests
import customtkinter as ctk

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

API_BASE = "https://open.er-api.com/v6/latest/"

CURRENCIES = {
    "USD": "US Dollar",
    "INR": "Indian Rupee",
    "EUR": "Euro",
    "GBP": "British Pound",
    "JPY": "Japanese Yen",
    "AUD": "Australian Dollar",
    "CAD": "Canadian Dollar",
    "CHF": "Swiss Franc",
    "CNY": "Chinese Yuan",
    "AED": "UAE Dirham",
    "SGD": "Singapore Dollar",
}


class CurrencyApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("FX Live Converter")
        self.geometry("460x600")
        self.resizable(False, False)

        self.cache = {}
        self.last_result = ""
        self.dropdown_items = [f"{code} - {name}" for code, name in CURRENCIES.items()]

        self.setup_widgets()
        self.run_conversion()

    def setup_widgets(self):
        # Top title + connection status
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=24, pady=(20, 8))

        ctk.CTkLabel(top, text="Currency Converter", font=("Segoe UI", 22, "bold")).pack(anchor="w")

        self.status_lbl = ctk.CTkLabel(
            top, text="Connecting...", font=("Segoe UI", 12), text_color="#94a3b8"
        )
        self.status_lbl.pack(anchor="w", pady=(2, 0))

        # Main card
        main_card = ctk.CTkFrame(self, corner_radius=14)
        main_card.pack(fill="x", padx=24, pady=10)

        ctk.CTkLabel(main_card, text="Amount", font=("Segoe UI", 12, "bold"), text_color="#9ca3af").pack(
            anchor="w", padx=18, pady=(16, 4)
        )

        self.amount_box = ctk.CTkEntry(main_card, height=42, font=("Segoe UI", 17, "bold"), corner_radius=8)
        self.amount_box.insert(0, "100")
        self.amount_box.pack(fill="x", padx=18)
        self.amount_box.bind("<KeyRelease>", self.on_input_change)

        ctk.CTkLabel(main_card, text="From", font=("Segoe UI", 12, "bold"), text_color="#9ca3af").pack(
            anchor="w", padx=18, pady=(12, 4)
        )

        self.from_box = ctk.CTkOptionMenu(
            main_card,
            values=self.dropdown_items,
            height=38,
            corner_radius=8,
            font=("Segoe UI", 13),
            command=self.on_input_change,
        )
        self.from_box.set("USD - US Dollar")
        self.from_box.pack(fill="x", padx=18)

        swap_btn = ctk.CTkButton(
            main_card,
            text="⇅ Swap",
            width=110,
            height=30,
            corner_radius=15,
            fg_color="#334155",
            hover_color="#475569",
            font=("Segoe UI", 12, "bold"),
            command=self.swap_selection,
        )
        swap_btn.pack(pady=(14, 4))

        ctk.CTkLabel(main_card, text="To", font=("Segoe UI", 12, "bold"), text_color="#9ca3af").pack(
            anchor="w", padx=18, pady=(4, 4)
        )

        self.to_box = ctk.CTkOptionMenu(
            main_card,
            values=self.dropdown_items,
            height=38,
            corner_radius=8,
            font=("Segoe UI", 13),
            command=self.on_input_change,
        )
        self.to_box.set("INR - Indian Rupee")
        self.to_box.pack(fill="x", padx=18)

        # Output area
        out_frame = ctk.CTkFrame(main_card, fg_color="#1e293b", corner_radius=10)
        out_frame.pack(fill="x", padx=18, pady=18)

        self.result_lbl = ctk.CTkLabel(
            out_frame, text="0.00 INR", font=("Segoe UI", 23, "bold"), text_color="#38bdf8"
        )
        self.result_lbl.pack(pady=(12, 2))

        self.unit_rate_lbl = ctk.CTkLabel(
            out_frame, text="1 USD = -- INR", font=("Segoe UI", 12), text_color="#94a3b8"
        )
        self.unit_rate_lbl.pack(pady=(0, 12))

        # History section
        hist_bar = ctk.CTkFrame(self, fg_color="transparent")
        hist_bar.pack(fill="x", padx=24, pady=(8, 4))

        ctk.CTkLabel(hist_bar, text="Saved Conversions", font=("Segoe UI", 12, "bold"), text_color="#9ca3af").pack(
            side="left"
        )

        ctk.CTkButton(
            hist_bar, text="+ Save", width=70, height=24, font=("Segoe UI", 11), command=self.save_history
        ).pack(side="right")

        self.log_area = ctk.CTkTextbox(self, height=105, corner_radius=10, font=("Consolas", 12), state="disabled")
        self.log_area.pack(fill="x", padx=24, pady=(0, 18))

    def on_input_change(self, _=None):
        self.run_conversion()

    def swap_selection(self):
        first = self.from_box.get()
        second = self.to_box.get()
        self.from_box.set(second)
        self.to_box.set(first)
        self.run_conversion()

    def run_conversion(self):
        # Keep network requests off the main GUI thread so typing doesn't lag
        t = threading.Thread(target=self.calculate, daemon=True)
        t.start()

    def calculate(self):
        text = self.amount_box.get().strip()
        if not text:
            self.after(0, lambda: self.result_lbl.configure(text="0.00"))
            return

        try:
            amt = float(text)
            if amt < 0:
                raise ValueError
        except ValueError:
            self.after(0, lambda: self.result_lbl.configure(text="Invalid amount"))
            return

        src_code = self.from_box.get().split(" - ")[0]
        dst_code = self.to_box.get().split(" - ")[0]

        rates = self.get_rates(src_code)
        if not rates or dst_code not in rates:
            return

        rate = rates[dst_code]
        converted = amt * rate
        self.last_result = f"{amt:,.2f} {src_code} -> {converted:,.2f} {dst_code}"

        self.after(0, self.update_ui, src_code, dst_code, rate, converted)

    def get_rates(self, base_code):
        if base_code in self.cache:
            return self.cache[base_code]

        self.after(0, lambda: self.status_lbl.configure(text="Fetching rates...", text_color="#facc15"))

        try:
            res = requests.get(API_BASE + base_code, timeout=6)
            res.raise_for_status()
            payload = res.json()

            if payload.get("result") == "success":
                self.cache[base_code] = payload["rates"]
                # API returns full UTC string like "Sun, 29 Nov 2026 00:00:01 +0000"
                updated = payload.get("time_last_update_utc", "")[:16]
                self.after(
                    0,
                    lambda: self.status_lbl.configure(
                        text=f"Live rates ({updated} UTC)", text_color="#4ade80"
                    ),
                )
                return payload["rates"]
        except Exception:
            self.after(
                0,
                lambda: self.status_lbl.configure(text="Offline / API error", text_color="#f87171"),
            )

        return None

    def update_ui(self, src, dst, rate, converted):
        self.result_lbl.configure(text=f"{converted:,.2f} {dst}")
        self.unit_rate_lbl.configure(text=f"1 {src} = {rate:.4f} {dst}")

    def save_history(self):
        if not self.last_result:
            return
        now = datetime.now().strftime("%H:%M:%S")
        line = f"[{now}] {self.last_result}\n"

        self.log_area.configure(state="normal")
        self.log_area.insert("1.0", line)
        self.log_area.configure(state="disabled")


if __name__ == "__main__":
    app = CurrencyApp()
    app.mainloop()

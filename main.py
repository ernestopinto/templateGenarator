import json
import os
import re
import sys
import tkinter as tk
from datetime import datetime
from tkinter import filedialog, messagebox, simpledialog, ttk

PLACEHOLDER_PATTERN = re.compile(r"\[(.*?)\]")


def get_data_file() -> str:
    base_dir = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else os.path.abspath(__file__))
    return os.path.join(base_dir, "templates.json")


def load_templates() -> list[dict]:
    path = get_data_file()
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_templates(templates: list[dict]) -> None:
    with open(get_data_file(), "w", encoding="utf-8") as f:
        json.dump(templates, f, indent=2, ensure_ascii=False)


class TemplateEditDialog(simpledialog.Dialog):
    def __init__(self, parent, title="Create New Template", name="", text=""):
        self.template_name = None
        self.template_text = None
        self._initial_name = name
        self._initial_text = text
        super().__init__(parent, title=title)

    def body(self, master):
        ttk.Label(master, text="Template name:").grid(row=0, column=0, sticky="w", padx=5, pady=5)
        self.name_entry = ttk.Entry(master, width=50)
        self.name_entry.grid(row=1, column=0, padx=5, pady=5)
        self.name_entry.insert(0, self._initial_name)

        ttk.Label(master, text="Template text (use [placeholder] for variable parts):").grid(
            row=2, column=0, sticky="w", padx=5, pady=5
        )
        self.text_widget = tk.Text(master, width=60, height=10)
        self.text_widget.grid(row=3, column=0, padx=5, pady=5, sticky="nsew")
        self.text_widget.insert("1.0", self._initial_text)

        master.grid_rowconfigure(3, weight=1)
        master.grid_columnconfigure(0, weight=1)
        master.pack(fill="both", expand=True)

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.resizable(True, True)
        return self.name_entry

    def validate(self):
        name = self.name_entry.get().strip()
        text = self.text_widget.get("1.0", "end-1c").strip()
        if not name:
            messagebox.showwarning("Missing name", "Please enter a template name.")
            return False
        if not text:
            messagebox.showwarning("Missing text", "Please enter the template text.")
            return False
        self.template_name = name
        self.template_text = text
        return True


class DeployDialog(simpledialog.Dialog):
    """Asks the user for a value for a single placeholder."""

    def __init__(self, parent, placeholder: str):
        self.placeholder = placeholder
        self.value = None
        super().__init__(parent, title="Fill placeholder")

    def body(self, master):
        ttk.Label(master, text=f"Value for [{self.placeholder}]:").grid(row=0, column=0, padx=5, pady=5)
        self.value_entry = ttk.Entry(master, width=50)
        self.value_entry.grid(row=1, column=0, padx=5, pady=5)
        return self.value_entry

    def validate(self):
        self.value = self.value_entry.get()
        return True


class TemplateApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Template Generator")
        self.geometry("600x400")

        self.templates = load_templates()

        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x", padx=10, pady=10)
        ttk.Button(toolbar, text="Create New Template", command=self.create_template).pack(side="left")

        self.tree = ttk.Treeview(self, columns=("name", "created"), show="headings")
        self.tree.heading("name", text="Name")
        self.tree.heading("created", text="Date of Creation")
        self.tree.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.tree.bind("<Double-1>", self.on_row_double_click)

        deploy_bar = ttk.Frame(self)
        deploy_bar.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(deploy_bar, text="Deploy", command=self.deploy_selected).pack(side="left")
        ttk.Button(deploy_bar, text="Edit", command=self.edit_selected).pack(side="left", padx=(10, 0))
        ttk.Button(deploy_bar, text="Delete", command=self.delete_selected).pack(side="left", padx=(10, 0))

        self.refresh_table()

    def refresh_table(self):
        self.tree.delete(*self.tree.get_children())
        for index, template in enumerate(self.templates):
            self.tree.insert("", "end", iid=str(index), values=(template["name"], template["created"]))

    def create_template(self):
        dialog = TemplateEditDialog(self, title="Create New Template")
        if dialog.template_name is None:
            return
        self.templates.append(
            {
                "name": dialog.template_name,
                "text": dialog.template_text,
                "created": datetime.now().strftime("%Y-%m-%d %H:%M"),
            }
        )
        save_templates(self.templates)
        self.refresh_table()

    def edit_selected(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("No selection", "Please select a template first.")
            return
        index = int(selection[0])
        template = self.templates[index]
        dialog = TemplateEditDialog(self, title="Edit Template", name=template["name"], text=template["text"])
        if dialog.template_name is None:
            return
        template["name"] = dialog.template_name
        template["text"] = dialog.template_text
        save_templates(self.templates)
        self.refresh_table()

    def get_selected_template(self) -> dict | None:
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("No selection", "Please select a template first.")
            return None
        return self.templates[int(selection[0])]

    def on_row_double_click(self, _event):
        self.deploy_selected()

    def delete_selected(self):
        selection = self.tree.selection()
        if not selection:
            messagebox.showinfo("No selection", "Please select a template first.")
            return
        index = int(selection[0])
        if messagebox.askyesno("Delete template", f"Delete '{self.templates[index]['name']}'?"):
            del self.templates[index]
            save_templates(self.templates)
            self.refresh_table()

    def deploy_selected(self):
        template = self.get_selected_template()
        if template is None:
            return

        text = template["text"]
        placeholders = list(dict.fromkeys(PLACEHOLDER_PATTERN.findall(text)))

        for placeholder in placeholders:
            dialog = DeployDialog(self, placeholder)
            if dialog.value is None:
                return  # user cancelled
            text = text.replace(f"[{placeholder}]", dialog.value)

        folder = filedialog.askdirectory(title="Choose folder to save the file")
        if not folder:
            return

        file_path = os.path.join(folder, f"{template['name']}.txt")
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(text)

        messagebox.showinfo("Done", f"File saved to:\n{file_path}")


if __name__ == "__main__":
    app = TemplateApp()
    app.mainloop()

"""
FinGuard AI - Financial Fraud Detection & Risk Analysis
Final-year CS (AI/ML) project - beginner-friendly desktop MVP.

Dataset: PaySim CSV from Kaggle.
Expected columns include:
step, type, amount, oldbalanceOrg, newbalanceOrig,
oldbalanceDest, newbalanceDest, isFraud

Run in Python IDLE:
1. Open this file in IDLE.
2. Press F5 (Run > Run Module).
3. Load your PaySim CSV, train the model, then analyze transactions.

This is an educational decision-support prototype, not a production banking system.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import pandas as pd
import numpy as np

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    precision_score, recall_score, f1_score, roc_auc_score,
    confusion_matrix, accuracy_score
)

APP_TITLE = "FinGuard AI | Financial Fraud Detection"
MAX_TRAIN_ROWS = 250_000
RANDOM_STATE = 42


def make_features(data):
    """Create numeric features from raw PaySim-like transaction columns."""
    df = data.copy()

    required = ["type", "amount", "oldbalanceOrg", "newbalanceOrig",
                "oldbalanceDest", "newbalanceDest"]
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError("Missing required columns: " + ", ".join(missing))

    for col in ["amount", "oldbalanceOrg", "newbalanceOrig",
                "oldbalanceDest", "newbalanceDest"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    if "step" not in df.columns:
        df["step"] = 0
    df["step"] = pd.to_numeric(df["step"], errors="coerce").fillna(0)

    # Account balance movement features
    df["origin_balance_change"] = df["oldbalanceOrg"] - df["newbalanceOrig"]
    df["destination_balance_change"] = df["newbalanceDest"] - df["oldbalanceDest"]
    df["amount_to_origin_balance"] = (
        df["amount"] / (df["oldbalanceOrg"] + 1.0)
    )
    df["amount_to_destination_balance"] = (
        df["amount"] / (df["oldbalanceDest"] + 1.0)
    )
    df["origin_balance_error"] = (
        df["oldbalanceOrg"] - df["amount"] - df["newbalanceOrig"]
    )
    df["destination_balance_error"] = (
        df["oldbalanceDest"] + df["amount"] - df["newbalanceDest"]
    )

    # Keep only model input features. Never use isFraud as an input.
    feature_cols = [
        "step", "amount", "oldbalanceOrg", "newbalanceOrig",
        "oldbalanceDest", "newbalanceDest", "origin_balance_change",
        "destination_balance_change", "amount_to_origin_balance",
        "amount_to_destination_balance", "origin_balance_error",
        "destination_balance_error", "type"
    ]
    features = df[feature_cols].copy()
    features["type"] = features["type"].astype(str).fillna("UNKNOWN")
    features = pd.get_dummies(features, columns=["type"], dtype=int)
    features = features.replace([np.inf, -np.inf], np.nan).fillna(0)
    return features


class FinGuardApp:
    def __init__(self, root):
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("1100x760")
        self.root.minsize(900, 650)

        self.raw_data = None
        self.model = None
        self.feature_columns = []
        self.metrics = {}
        self.dataset_path = ""

        self.setup_style()
        self.build_ui()

    def setup_style(self):
        self.root.configure(bg="#101827")
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("TFrame", background="#101827")
        style.configure("TLabel", background="#101827", foreground="#e7edf5",
                        font=("Arial", 10))
        style.configure("Title.TLabel", font=("Arial", 22, "bold"),
                        foreground="#ffffff")
        style.configure("Subtitle.TLabel", font=("Arial", 10),
                        foreground="#aab8ca")
        style.configure("TButton", font=("Arial", 10, "bold"),
                        padding=8, background="#2563eb", foreground="white")
        style.map("TButton", background=[("active", "#1d4ed8")])
        style.configure("Treeview", background="#182337",
                        fieldbackground="#182337", foreground="#e7edf5",
                        rowheight=26)
        style.configure("Treeview.Heading", background="#26364f",
                        foreground="white", font=("Arial", 9, "bold"))
        # Explicit progress-bar colors make the filled portion visible on dark UI.
        style.configure("Risk.Horizontal.TProgressbar",
                       troughcolor="#26364f", background="#22c55e",
                       bordercolor="#26364f", lightcolor="#22c55e",
                       darkcolor="#22c55e", thickness=18)
        style.configure("TLabelframe", background="#101827",
                        foreground="#e7edf5")
        style.configure("TLabelframe.Label", background="#101827",
                        foreground="#9ec5ff", font=("Arial", 10, "bold"))

    def build_ui(self):
        header = ttk.Frame(self.root, padding=(20, 16))
        header.pack(fill="x")
        ttk.Label(header, text="FinGuard AI", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Financial Fraud Detection • Transaction Risk Analysis",
            style="Subtitle.TLabel"
        ).pack(anchor="w", pady=(4, 0))

        toolbar = ttk.Frame(self.root, padding=(20, 0, 20, 12))
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="1. Load Dataset", command=self.load_dataset).pack(
            side="left", padx=(0, 8))
        ttk.Button(toolbar, text="2. Train ML Model", command=self.train_model).pack(
            side="left", padx=8)
        ttk.Button(toolbar, text="Analyze CSV", command=self.analyze_csv).pack(
            side="left", padx=8)
        ttk.Button(toolbar, text="Export Report", command=self.export_report).pack(
            side="left", padx=8)

        self.status_var = tk.StringVar(value="Please load the PaySim CSV dataset.")
        ttk.Label(self.root, textvariable=self.status_var,
                  style="Subtitle.TLabel", padding=(20, 0, 20, 10)).pack(anchor="w")

        metrics_frame = ttk.Frame(self.root, padding=(20, 0, 20, 12))
        metrics_frame.pack(fill="x")
        self.metric_vars = {}
        for title, key in [
            ("Dataset rows", "rows"), ("Fraud cases", "fraud"),
            ("Model accuracy", "accuracy"), ("F1 score", "f1")
        ]:
            card = ttk.LabelFrame(metrics_frame, text=title, padding=12)
            card.pack(side="left", fill="both", expand=True, padx=5)
            var = tk.StringVar(value="—")
            self.metric_vars[key] = var
            ttk.Label(card, textvariable=var, font=("Arial", 17, "bold"),
                      foreground="#7dd3fc").pack()

        main = ttk.Frame(self.root, padding=(20, 0, 20, 16))
        main.pack(fill="both", expand=True)

        input_frame = ttk.LabelFrame(main, text="Analyze a Transaction", padding=12)
        input_frame.pack(side="left", fill="y", padx=(0, 12))

        self.input_vars = {}
        fields = [
            ("Transaction type", "type", "TRANSFER"),
            ("Amount", "amount", "10000"),
            ("Origin old balance", "oldbalanceOrg", "20000"),
            ("Origin new balance", "newbalanceOrig", "10000"),
            ("Destination old balance", "oldbalanceDest", "0"),
            ("Destination new balance", "newbalanceDest", "10000"),
            ("Time step (optional)", "step", "1")
        ]

        for row, (label, key, default) in enumerate(fields):
            ttk.Label(input_frame, text=label).grid(
                row=row, column=0, sticky="w", pady=5)
            var = tk.StringVar(value=default)
            self.input_vars[key] = var
            if key == "type":
                widget = ttk.Combobox(
                    input_frame, textvariable=var, width=22,
                    values=["PAYMENT", "TRANSFER", "CASH_OUT",
                            "CASH_IN", "DEBIT"], state="readonly")
            else:
                widget = ttk.Entry(input_frame, textvariable=var, width=25)
            widget.grid(row=row, column=1, sticky="ew", pady=5, padx=(8, 0))

        ttk.Button(input_frame, text="Predict Fraud Risk",
                   command=self.predict_single).grid(
            row=len(fields), column=0, columnspan=2, sticky="ew", pady=(14, 6))
        ttk.Button(input_frame, text="Clear Result",
                   command=self.clear_result).grid(
            row=len(fields) + 1, column=0, columnspan=2, sticky="ew")

        result_frame = ttk.LabelFrame(main, text="Prediction & Investigation", padding=12)
        result_frame.pack(side="left", fill="both", expand=True)

        self.result_title = tk.StringVar(value="No transaction analyzed")
        ttk.Label(result_frame, textvariable=self.result_title,
                  font=("Arial", 18, "bold"), foreground="#7dd3fc").pack(anchor="w")
        self.result_probability = tk.StringVar(value="Fraud probability: —")
        ttk.Label(result_frame, textvariable=self.result_probability,
                  font=("Arial", 12, "bold")).pack(anchor="w", pady=(8, 4))

        self.progress = ttk.Progressbar(
            result_frame, maximum=100, length=400,
            style="Risk.Horizontal.TProgressbar")
        self.progress.pack(fill="x", pady=(0, 12))

        ttk.Label(result_frame, text="Risk explanation",
                  font=("Arial", 11, "bold"), foreground="#9ec5ff").pack(anchor="w")
        self.explanation = tk.Text(
            result_frame, height=9, wrap="word", bg="#182337",
            fg="#e7edf5", insertbackground="white", relief="flat",
            font=("Arial", 10), padx=10, pady=10)
        self.explanation.pack(fill="both", expand=True, pady=(6, 12))
        self.explanation.insert("1.0", "Load data and train the model first.")
        self.explanation.configure(state="disabled")

        self.results_frame = ttk.LabelFrame(
            self.root, text="Recent Batch Results", padding=10)
        self.results_frame.pack(fill="x", padx=20, pady=(0, 16))
        self.results_tree = ttk.Treeview(
            self.results_frame, columns=("amount", "probability", "risk"),
            show="headings", height=5)
        self.results_tree.heading("amount", text="Amount")
        self.results_tree.heading("probability", text="Fraud probability")
        self.results_tree.heading("risk", text="Risk category")
        self.results_tree.column("amount", width=180, anchor="center")
        self.results_tree.column("probability", width=220, anchor="center")
        self.results_tree.column("risk", width=180, anchor="center")
        self.results_tree.pack(fill="x")

    def load_dataset(self):
        path = filedialog.askopenfilename(
            title="Select PaySim CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            self.status_var.set("Loading dataset... please wait.")
            self.root.update_idletasks()
            data = pd.read_csv(path, low_memory=False)
            if "isFraud" not in data.columns:
                raise ValueError("Dataset must contain an 'isFraud' label column.")
            self.raw_data = data
            self.dataset_path = path
            fraud_count = int(pd.to_numeric(data["isFraud"], errors="coerce").fillna(0).sum())
            self.metric_vars["rows"].set(f"{len(data):,}")
            self.metric_vars["fraud"].set(f"{fraud_count:,}")
            self.status_var.set(
                f"Loaded: {path.split('/')[-1]} | {len(data):,} rows"
            )
            messagebox.showinfo(
                "Dataset loaded",
                f"Rows: {len(data):,}\nFraud cases: {fraud_count:,}\n\n"
                "Click 'Train ML Model' to start training."
            )
        except Exception as exc:
            self.status_var.set("Dataset loading failed.")
            messagebox.showerror("Load error", str(exc))

    def train_model(self):
        if self.raw_data is None:
            messagebox.showwarning("Dataset required", "Load the PaySim CSV first.")
            return
        try:
            self.status_var.set("Preparing features and training model...")
            self.root.update_idletasks()

            data = self.raw_data.copy()
            data["isFraud"] = pd.to_numeric(data["isFraud"], errors="coerce")
            data = data.dropna(subset=["isFraud"])
            data = data[data["isFraud"].isin([0, 1])]

            # Keep every fraud row and sample legitimate rows to limit memory/time.
            fraud = data[data["isFraud"] == 1]
            legitimate = data[data["isFraud"] == 0]
            keep_legitimate = min(len(legitimate), MAX_TRAIN_ROWS)
            legitimate = legitimate.sample(
                n=keep_legitimate, random_state=RANDOM_STATE
            )
            sampled = pd.concat([fraud, legitimate], ignore_index=True)
            sampled = sampled.sample(frac=1, random_state=RANDOM_STATE).reset_index(drop=True)

            y = sampled["isFraud"].astype(int)
            X = make_features(sampled)
            self.feature_columns = list(X.columns)

            if y.nunique() < 2:
                raise ValueError(
                    "Training data must contain both fraud and legitimate examples. "
                    "Try a larger or different dataset."
                )

            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=RANDOM_STATE, stratify=y
            )

            model = RandomForestClassifier(
                n_estimators=120,
                max_depth=18,
                min_samples_leaf=2,
                class_weight="balanced_subsample",
                n_jobs=-1,
                random_state=RANDOM_STATE
            )
            model.fit(X_train, y_train)
            predictions = model.predict(X_test)
            probabilities = model.predict_proba(X_test)[:, 1]

            self.model = model
            self.metrics = {
                "accuracy": accuracy_score(y_test, predictions),
                "precision": precision_score(y_test, predictions, zero_division=0),
                "recall": recall_score(y_test, predictions, zero_division=0),
                "f1": f1_score(y_test, predictions, zero_division=0),
                "auc": roc_auc_score(y_test, probabilities),
                "confusion": confusion_matrix(y_test, predictions).tolist(),
                "train_rows": len(X_train),
                "test_rows": len(X_test)
            }

            self.metric_vars["accuracy"].set(f"{self.metrics['accuracy']:.1%}")
            self.metric_vars["f1"].set(f"{self.metrics['f1']:.3f}")
            self.status_var.set(
                "Model trained successfully | "
                f"Precision {self.metrics['precision']:.3f} | "
                f"Recall {self.metrics['recall']:.3f} | "
                f"ROC-AUC {self.metrics['auc']:.3f}"
            )
            messagebox.showinfo(
                "Training complete",
                "Random Forest model trained successfully.\n\n"
                f"Precision: {self.metrics['precision']:.3f}\n"
                f"Recall: {self.metrics['recall']:.3f}\n"
                f"F1-score: {self.metrics['f1']:.3f}\n"
                f"ROC-AUC: {self.metrics['auc']:.3f}\n\n"
                "You can now analyze individual transactions or a CSV batch."
            )
        except Exception as exc:
            self.status_var.set("Training failed.")
            messagebox.showerror("Training error", str(exc))

    def get_transaction(self):
        try:
            transaction = {
                "type": self.input_vars["type"].get(),
                "amount": float(self.input_vars["amount"].get()),
                "oldbalanceOrg": float(self.input_vars["oldbalanceOrg"].get()),
                "newbalanceOrig": float(self.input_vars["newbalanceOrig"].get()),
                "oldbalanceDest": float(self.input_vars["oldbalanceDest"].get()),
                "newbalanceDest": float(self.input_vars["newbalanceDest"].get()),
                "step": float(self.input_vars["step"].get() or 0)
            }
            if transaction["amount"] < 0:
                raise ValueError("Amount cannot be negative.")
            return pd.DataFrame([transaction])
        except ValueError as exc:
            raise ValueError("Please enter valid numeric values. " + str(exc))

    def aligned_features(self, data):
        features = make_features(data)
        features = features.reindex(columns=self.feature_columns, fill_value=0)
        return features

    def risk_category(self, probability):
        if probability >= 0.70:
            return "HIGH RISK"
        if probability >= 0.30:
            return "MEDIUM RISK"
        return "LOW RISK"

    def predict_single(self):
        if self.model is None:
            messagebox.showwarning("Model required", "Load data and train the model first.")
            return
        try:
            transaction = self.get_transaction()
            features = self.aligned_features(transaction)
            probability = float(self.model.predict_proba(features)[0][1])
            category = self.risk_category(probability)

            self.result_title.set(category)
            self.result_probability.set(f"Estimated fraud probability: {probability:.2%}")
            self.update_risk_bar(probability)

            notes = [
                f"Transaction type: {transaction.iloc[0]['type']}",
                f"Amount: {transaction.iloc[0]['amount']:,.2f}",
                f"Model probability: {probability:.2%}",
                f"Risk category: {category}",
                "",
                "Feature checks:"
            ]
            row = transaction.iloc[0]
            if row["amount"] > 200000:
                notes.append("• High transaction amount compared with a basic threshold.")
            if row["amount"] > row["oldbalanceOrg"]:
                notes.append("• Amount exceeds the origin account's starting balance.")
            if row["type"] in ["TRANSFER", "CASH_OUT"]:
                notes.append("• Transaction type is commonly reviewed in fraud monitoring.")
            if abs(row["oldbalanceOrg"] - row["amount"] - row["newbalanceOrig"]) > 1:
                notes.append("• Origin balance movement does not match amount exactly.")
            if len(notes) == 6:
                notes.append("• No simple rule-based warning triggered.")

            notes.extend([
                "",
                "Important: probability is a model estimate, not proof of fraud.",
                "The rule checks are simple investigation hints, not model explanations."
            ])
            self.set_explanation("\n".join(notes))
            self.add_batch_row(row["amount"], probability, category)
        except Exception as exc:
            messagebox.showerror("Prediction error", str(exc))

    def set_explanation(self, text):
        self.explanation.configure(state="normal")
        self.explanation.delete("1.0", "end")
        self.explanation.insert("1.0", text)
        self.explanation.configure(state="disabled")

    def update_risk_bar(self, probability):
        """Update visible bar fill and color from the predicted probability."""
        probability = max(0.0, min(1.0, float(probability)))
        category = self.risk_category(probability)
        colors = {
            "LOW RISK": "#22c55e",
            "MEDIUM RISK": "#f59e0b",
            "HIGH RISK": "#ef4444"
        }
        color = colors[category]
        style = ttk.Style()
        style.configure("Risk.Horizontal.TProgressbar",
                       troughcolor="#26364f", background=color,
                       bordercolor="#26364f", lightcolor=color,
                       darkcolor=color, thickness=18)
        self.progress.configure(maximum=100, value=probability * 100)
        self.root.update_idletasks()

    def clear_result(self):
        self.result_title.set("No transaction analyzed")
        self.result_probability.set("Fraud probability: —")
        self.progress["value"] = 0
        self.set_explanation("Enter transaction details and click Predict Fraud Risk.")

    def add_batch_row(self, amount, probability, category):
        self.results_tree.insert(
            "", 0, values=(f"{amount:,.2f}", f"{probability:.2%}", category)
        )
        children = self.results_tree.get_children()
        for item in children[20:]:
            self.results_tree.delete(item)

    def show_batch_results(self, data, probabilities):
        """Show up to 20 most recent rows from a batch in the GUI table."""
        for item in self.results_tree.get_children():
            self.results_tree.delete(item)

        start = max(0, len(data) - 20)
        for idx in range(len(data) - 1, start - 1, -1):
            amount = float(pd.to_numeric(data.iloc[idx]["amount"], errors="coerce") or 0)
            probability = float(probabilities[idx])
            category = self.risk_category(probability)
            self.results_tree.insert(
                "", "end",
                values=(f"{amount:,.2f}", f"{probability:.2%}", category)
            )

        if len(probabilities):
            max_probability = float(np.max(probabilities))
            self.update_risk_bar(max_probability)
            self.result_title.set("Batch analysis complete")
            self.result_probability.set(
                f"Highest fraud probability in batch: {max_probability:.2%}"
            )

    def analyze_csv(self):
        if self.model is None:
            messagebox.showwarning("Model required", "Train the model first.")
            return
        path = filedialog.askopenfilename(
            title="Select transaction CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            data = pd.read_csv(path, low_memory=False)
            features = self.aligned_features(data)
            probabilities = self.model.predict_proba(features)[:, 1]
            data["fraud_probability"] = probabilities
            data["risk_category"] = [self.risk_category(p) for p in probabilities]

            # Populate the GUI immediately, whether or not the user saves a report.
            self.show_batch_results(data, probabilities)
            high = int((data["risk_category"] == "HIGH RISK").sum())
            medium = int((data["risk_category"] == "MEDIUM RISK").sum())
            self.status_var.set(
                f"Batch analyzed: {len(data):,} transactions | "
                f"High risk: {high:,} | Medium risk: {medium:,}"
            )

            save_path = filedialog.asksaveasfilename(
                title="Save analyzed transactions",
                defaultextension=".csv",
                filetypes=[("CSV files", "*.csv")],
                initialfile="finguard_analysis.csv"
            )
            if save_path:
                data.to_csv(save_path, index=False)
                messagebox.showinfo(
                    "Batch analysis complete",
                    f"Analyzed {len(data):,} transactions.\n"
                    f"High risk: {high:,}\nMedium risk: {medium:,}\n\n"
                    f"Saved report:\n{save_path}"
                )
        except Exception as exc:
            messagebox.showerror("Batch analysis error", str(exc))

    def export_report(self):
        if not self.metrics:
            messagebox.showwarning("No report", "Train the model before exporting.")
            return
        path = filedialog.asksaveasfilename(
            title="Save model report",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt")],
            initialfile="FinGuard_AI_Model_Report.txt"
        )
        if not path:
            return
        report = [
            "FinGuard AI - Model Evaluation Report",
            "=" * 42,
            f"Dataset: {self.dataset_path}",
            f"Training rows: {self.metrics['train_rows']:,}",
            f"Testing rows: {self.metrics['test_rows']:,}",
            "",
            f"Accuracy:  {self.metrics['accuracy']:.4f}",
            f"Precision: {self.metrics['precision']:.4f}",
            f"Recall:    {self.metrics['recall']:.4f}",
            f"F1-score:  {self.metrics['f1']:.4f}",
            f"ROC-AUC:  {self.metrics['auc']:.4f}",
            "",
            "Confusion matrix [ [TN, FP], [FN, TP] ]:",
            str(self.metrics["confusion"]),
            "",
            "Note: Educational prototype. Do not use as a sole basis for real financial decisions."
        ]
        try:
            with open(path, "w", encoding="utf-8") as file:
                file.write("\n".join(report))
            messagebox.showinfo("Report exported", f"Report saved to:\n{path}")
        except Exception as exc:
            messagebox.showerror("Export error", str(exc))


def main():
    root = tk.Tk()
    FinGuardApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

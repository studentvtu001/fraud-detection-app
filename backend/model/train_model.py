import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report
import joblib
import os

def train_model():
    # 1. Load Data
    if not os.path.exists("fraud_data.csv"):
        print("Data file not found, running generator...")
        import generate_data
        generate_data.generate_synthetic_data().to_csv("fraud_data.csv", index=False)
        
    df = pd.read_csv("fraud_data.csv")
    
    X = df.drop("isFraud", axis=1)
    y = df["isFraud"]
    
    # 2. Split Data
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
    
    # 3. Train Model
    print("Training Random Forest Model...")
    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(X_train, y_train)
    
    # 4. Evaluate
    y_pred = model.predict(X_test)
    print("Accuracy:", accuracy_score(y_test, y_pred))
    print("\nReport:\n", classification_report(y_test, y_pred))
    
    # 5. Save Model
    joblib.dump(model, "fraud_model.pkl")
    print("Model saved to fraud_model.pkl")

    # Save feature names to ensure input order match during inference
    joblib.dump(list(X.columns), "model_features.pkl")
    print("Feature list saved to model_features.pkl")

if __name__ == "__main__":
    train_model()

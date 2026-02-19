import pandas as pd
import numpy as np
import random

def generate_synthetic_data(num_samples=10000):
    """
    Generates a synthetic dataset for fraud detection.
    Features:
    - amount: Transaction amount
    - type: Payment, Transfer, Cash_Out, etc.
    - oldbalanceOrg: Balance before transaction
    - newbalanceOrig: Balance after transaction
    - isFraud: 0 or 1 (Target)
    """
    np.random.seed(42)
    
    data = []
    
    for _ in range(num_samples):
        is_fraud = np.random.choice([0, 1], p=[0.95, 0.05]) # 5% fraud rate
        
        # Transaction types
        tx_type = np.random.choice(['PAYMENT', 'TRANSFER', 'CASH_OUT', 'DEBIT'], p=[0.4, 0.2, 0.3, 0.1])
        
        # Logic for amounts based on fraud status
        if is_fraud:
            amount = np.random.uniform(5000, 100000) # Fraud tends to be higher
            old_balance = amount 
            new_balance = 0 # Draining the account
            if tx_type not in ['TRANSFER', 'CASH_OUT']:
                tx_type = 'CASH_OUT' # Force fraud to be cash out or transfer largely
        else:
            amount = np.random.uniform(10, 5000)
            old_balance = np.random.uniform(5000, 50000)
            new_balance = old_balance - amount
            
        data.append({
            'type': tx_type,
            'amount': round(amount, 2),
            'oldbalanceOrg': round(old_balance, 2),
            'newbalanceOrig': round(new_balance, 2),
            'isFraud': is_fraud
        })
        
    df = pd.DataFrame(data)
    # One-hot encode the 'type' column to make it ML-ready immediately
    df = pd.get_dummies(df, columns=['type'], prefix='type')
    
    # Ensure all columns exist even if random sampling missed one (rare but safe)
    expected_cols = ['type_CASH_OUT', 'type_DEBIT', 'type_PAYMENT', 'type_TRANSFER']
    for col in expected_cols:
        if col not in df.columns:
            df[col] = 0
            
    # Reorder columns to be consistent
    cols = ['amount', 'oldbalanceOrg', 'newbalanceOrig'] + expected_cols + ['isFraud']
    df = df[cols]
    
    print(f"Generated {num_samples} transactions. Fraud count: {df['isFraud'].sum()}")
    return df

if __name__ == "__main__":
    df = generate_synthetic_data()
    df.to_csv("fraud_data.csv", index=False)

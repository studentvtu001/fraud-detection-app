import LinkScanner from './components/LinkScanner';
import PaymentFraudChecker from './components/PaymentFraudChecker';

function App() {
  return (
    <div className="app">

      <header className="header">
        <div className="brand-icon">
          <svg width="36" height="36" viewBox="0 0 24 24" fill="none">
            <path d="M12 2l7 3v5c0 5-3.8 9.7-7 11-3.2-1.3-7-6-7-11V5l7-3z" stroke="#66f0ff" strokeWidth="1.1" />
          </svg>
        </div>

        <div className="title-wrap">
          <div className="title">Fraud Detection System</div>
          <div className="subtitle">Scan links and verify payments safely</div>
        </div>

        <div style={{ flex: 1 }}></div>
      </header>

      <main className="main">
        <LinkScanner />
        <PaymentFraudChecker />
      </main>

    </div>
  );
}

export default App;

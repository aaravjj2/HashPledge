import React, { useState, useEffect } from 'react';
import { listMiners, topupMiner } from '../api/client';
import { Miner } from '../models/types';

export const MinerPanel: React.FC = () => {
  const [miners, setMiners] = useState<Miner[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [topupAmount, setTopupAmount] = useState<string>('10000');
  const [topupResult, setTopupResult] = useState<string>('');
  const [topupLoading, setTopupLoading] = useState(false);

  const loadMiners = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await listMiners();
      setMiners(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load miners');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMiners();
    const interval = setInterval(loadMiners, 3000);
    return () => clearInterval(interval);
  }, []);

  const handleTopup = async (minerId: string) => {
    const amount = parseInt(topupAmount, 10);
    if (isNaN(amount) || amount <= 0) {
      setTopupResult('Invalid amount');
      return;
    }

    try {
      setTopupLoading(true);
      setTopupResult('');
      await topupMiner(minerId, amount);
      setTopupResult(`✓ Topped up ${amount} sats`);
      await loadMiners();
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Topup failed';
      setTopupResult(`✗ ${msg}`);
    } finally {
      setTopupLoading(false);
    }
  };

  if (loading && miners.length === 0) {
    return (
      <div className="card" data-testid="miner-panel">
        <h2>Miner Capacity</h2>
        <div style={{ padding: '1rem', color: '#888' }}>Loading miners...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="card" data-testid="miner-panel">
        <h2>Miner Capacity</h2>
        <div style={{ padding: '1rem', color: '#f87171' }}>Error: {error}</div>
      </div>
    );
  }

  return (
    <div className="card" data-testid="miner-panel">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
        <h2>Miner Capacity</h2>
        <button
          data-testid="load-miners-btn"
          onClick={loadMiners}
          disabled={loading}
          style={{
            padding: '0.375rem 0.75rem',
            background: loading ? '#555' : '#333',
            color: '#fff',
            border: '1px solid #444',
            borderRadius: '0.25rem',
            cursor: loading ? 'not-allowed' : 'pointer',
            fontSize: '0.75rem',
          }}
        >
          {loading ? 'Loading...' : 'Refresh'}
        </button>
      </div>
      {miners.length === 0 ? (
        <div style={{ padding: '1rem', color: '#888' }}>No miners available</div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          {miners.map((miner) => (
            <div
              key={miner.miner_id}
              style={{
                display: 'flex',
                flexDirection: 'column',
                gap: '0.75rem',
                padding: '1rem',
                background: 'rgba(255, 255, 255, 0.05)',
                borderRadius: '0.5rem',
              }}
            >
              <div style={{ fontWeight: 'bold', fontSize: '0.875rem', color: '#a78bfa' }}>
                {miner.miner_id}
              </div>
              
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.75rem', fontSize: '0.875rem' }}>
                <div>
                  <div style={{ color: '#888', marginBottom: '0.25rem' }}>Capacity</div>
                  <div data-testid="miner-capacity" style={{ fontWeight: '600', color: '#06b6d4' }}>
                    {miner.bond_capacity_sats.toLocaleString()} sats
                  </div>
                </div>
                
                <div>
                  <div style={{ color: '#888', marginBottom: '0.25rem' }}>Reserved</div>
                  <div data-testid="miner-reserved" style={{ fontWeight: '600', color: '#f59e0b' }}>
                    {miner.reserved_bond.toLocaleString()} sats
                  </div>
                </div>
                
                <div>
                  <div style={{ color: '#888', marginBottom: '0.25rem' }}>Available</div>
                  <div data-testid="miner-available" style={{ fontWeight: '600', color: '#10b981' }}>
                    {miner.available_bond.toLocaleString()} sats
                  </div>
                </div>
                
                <div>
                  <div style={{ color: '#888', marginBottom: '0.25rem' }}>Reputation</div>
                  <div data-testid="miner-reputation" style={{ fontWeight: '600' }}>
                    {miner.reputation.toFixed(2)}
                  </div>
                </div>
              </div>

              <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginTop: '0.5rem' }}>
                <div style={{ fontSize: '0.75rem', color: '#888' }}>DEMO Topup:</div>
                <input
                  type="number"
                  data-testid="miner-topup-amount"
                  value={topupAmount}
                  onChange={(e) => setTopupAmount(e.target.value)}
                  placeholder="Amount (sats)"
                  style={{
                    flex: '1',
                    padding: '0.375rem 0.5rem',
                    background: 'rgba(0, 0, 0, 0.3)',
                    border: '1px solid rgba(255, 255, 255, 0.2)',
                    borderRadius: '0.25rem',
                    color: 'white',
                    fontSize: '0.875rem',
                  }}
                  disabled={topupLoading}
                />
                <button
                  data-testid="miner-topup-btn"
                  onClick={() => handleTopup(miner.miner_id)}
                  disabled={topupLoading}
                  style={{
                    padding: '0.375rem 0.75rem',
                    background: topupLoading ? '#555' : '#8b5cf6',
                    color: 'white',
                    border: 'none',
                    borderRadius: '0.25rem',
                    cursor: topupLoading ? 'not-allowed' : 'pointer',
                    fontSize: '0.875rem',
                    fontWeight: '500',
                  }}
                >
                  {topupLoading ? 'Topping up...' : 'Top up'}
                </button>
              </div>

              {topupResult && (
                <div
                  data-testid="miner-topup-result"
                  style={{
                    fontSize: '0.75rem',
                    padding: '0.5rem',
                    borderRadius: '0.25rem',
                    background: topupResult.startsWith('✓')
                      ? 'rgba(16, 185, 129, 0.1)'
                      : 'rgba(248, 113, 113, 0.1)',
                    color: topupResult.startsWith('✓') ? '#10b981' : '#f87171',
                  }}
                >
                  {topupResult}
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

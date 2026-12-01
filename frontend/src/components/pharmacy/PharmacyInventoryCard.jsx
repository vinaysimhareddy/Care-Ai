import React, { useState, useEffect, useCallback } from 'react';
import { Package, Search, AlertTriangle, RefreshCw, Pill } from 'lucide-react';
import Card from '../common/Card';
import Badge from '../common/Badge';
import Button from '../common/Button';
import pharmacyAiService from '../../services/pharmacyAiService';

export function PharmacyInventoryCard() {
  const [items, setItems] = useState([]);
  const [search, setSearch] = useState('');
  const [lowStockOnly, setLowStockOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadInventory = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const res = await pharmacyAiService.getInventory({
        search: search || undefined,
        low_stock_only: lowStockOnly,
        limit: 50,
      });
      setItems(Array.isArray(res) ? res : []);
    } catch (err) {
      setError(err.message || 'Unable to load pharmacy inventory records.');
    } finally {
      setLoading(false);
    }
  }, [search, lowStockOnly]);

  useEffect(() => {
    loadInventory();
  }, [loadInventory]);

  return (
    <Card className="glass-panel" style={{ padding: '1.5rem' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '1rem',
          marginBottom: '1rem',
        }}
      >
        <div>
          <h3 style={{ fontSize: '1.125rem', fontWeight: 700, margin: 0, display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
            <Package size={20} color="#0284c7" /> Live Medicine Inventory & Stock Availability
          </h3>
          <span style={{ fontSize: '0.8125rem', color: 'var(--secondary-500)' }}>
            Real-time dispensary stock quantities, prescription requirements, and storage rules from database records.
          </span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.625rem', flexWrap: 'wrap' }}>
          <div style={{ position: 'relative', width: '210px' }}>
            <Search size={14} style={{ position: 'absolute', left: '10px', top: '10px', color: 'var(--secondary-400)' }} />
            <input
              type="text"
              aria-label="Search medicine inventory"
              placeholder="Search medicine or category..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{
                width: '100%',
                padding: '0.45rem 0.75rem 0.45rem 2rem',
                fontSize: '0.8125rem',
                border: '1px solid var(--secondary-200)',
                borderRadius: 'var(--radius-md)',
                outline: 'none',
              }}
            />
          </div>

          <label style={{ display: 'flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.8125rem', color: 'var(--secondary-700)', cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={lowStockOnly}
              onChange={(e) => setLowStockOnly(e.target.checked)}
            />
            Low Stock Only
          </label>

          <Button size="sm" variant="outline" onClick={loadInventory} disabled={loading}>
            <RefreshCw size={13} className={loading ? 'animate-spin' : ''} style={{ marginRight: '0.25rem' }} /> Refresh
          </Button>
        </div>
      </div>

      {error ? (
        <div style={{ background: '#fff1f2', border: '1px solid #fecdd3', color: '#be123c', padding: '0.85rem', borderRadius: 'var(--radius-md)', fontSize: '0.8125rem' }}>
          <AlertTriangle size={15} style={{ display: 'inline', marginRight: '0.4rem' }} /> {error}
        </div>
      ) : loading ? (
        <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--secondary-500)', fontSize: '0.875rem' }}>
          Loading medicine inventory...
        </div>
      ) : items.length === 0 ? (
        <div style={{ padding: '2rem', textAlign: 'center', color: 'var(--secondary-500)', fontSize: '0.875rem' }}>
          <Pill size={28} style={{ margin: '0 auto 0.5rem', opacity: 0.35 }} />
          <div>No medicine inventory records match your filter.</div>
        </div>
      ) : (
        <div style={{ overflowX: 'auto' }}>
          <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.84rem' }}>
            <thead>
              <tr style={{ borderBottom: '2px solid var(--secondary-200)', color: 'var(--secondary-600)', textAlign: 'left' }}>
                <th style={{ padding: '0.65rem 0.75rem' }}>Medicine</th>
                <th style={{ padding: '0.65rem 0.75rem' }}>Category & Form</th>
                <th style={{ padding: '0.65rem 0.75rem' }}>Available Stock</th>
                <th style={{ padding: '0.65rem 0.75rem' }}>Dispense Rule</th>
                <th style={{ padding: '0.65rem 0.75rem' }}>Storage</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} style={{ borderBottom: '1px solid var(--secondary-100)' }}>
                  <td style={{ padding: '0.75rem' }}>
                    <div style={{ fontWeight: 700, color: 'var(--secondary-900)' }}>{item.medicine_name}</div>
                    {item.generic_name && (
                      <div style={{ fontSize: '0.75rem', color: 'var(--secondary-500)' }}>
                        Generic: {item.generic_name} • {item.strength}
                      </div>
                    )}
                  </td>
                  <td style={{ padding: '0.75rem' }}>
                    <div>{item.category}</div>
                    <div style={{ fontSize: '0.75rem', color: 'var(--secondary-500)' }}>{item.dosage_form}</div>
                  </td>
                  <td style={{ padding: '0.75rem' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', flexWrap: 'wrap' }}>
                      <strong style={{ color: item.is_low_stock ? '#be123c' : '#0f766e' }}>
                        {item.stock_quantity} {item.unit}
                      </strong>
                      {item.is_low_stock ? (
                        <Badge variant="rose">Low Stock (≤ {item.reorder_level})</Badge>
                      ) : (
                        <Badge variant="green">In Stock</Badge>
                      )}
                    </div>
                  </td>
                  <td style={{ padding: '0.75rem' }}>
                    {item.requires_prescription ? (
                      <Badge variant="amber">Rx Required</Badge>
                    ) : (
                      <Badge variant="teal">OTC / Non-Rx</Badge>
                    )}
                  </td>
                  <td style={{ padding: '0.75rem', fontSize: '0.78rem', color: 'var(--secondary-600)', maxWidth: '240px' }}>
                    {item.storage_instructions || 'Controlled room temperature'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

export default PharmacyInventoryCard;

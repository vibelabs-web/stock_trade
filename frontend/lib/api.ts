/**
 * 백엔드 API 클라이언트
 */
import axios from 'axios';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// 타입 정의
export interface StockInfo {
  code: string;
  name: string;
  market: string;
  prev_close?: number;
}

export interface TradingConfig {
  total_capital: number;
  k_value: number;
  test_mode: boolean;
  // 익절 설정
  take_profit_type: 'range' | 'fixed';  // "range" (변동폭 비례) 또는 "fixed" (고정 %)
  take_profit_multiplier: number;  // 변동폭 비례 시 승수 (M)
  take_profit_pct: number;  // 고정 % 익절 시 목표 수익률
}

export interface StockConfig {
  symbol: string;
  name: string;
  market: string;
}

export interface Config {
  stock: StockConfig;
  trading: TradingConfig;
  last_updated?: string;
}

export interface TradeLog {
  date: string;
  time: string;
  symbol: string;
  price: number;
  quantity: number;
  atr: number;
  total_amount: number;
}

export interface TradingStatus {
  status: string;
  bot_running: boolean;
  current_price?: number;
  target_price?: number;
  open_price?: number;
  range_14min?: number;
  atr?: number;
  atr_pct?: number;
  risk_level?: string;
  buy_qty?: number;
  bought?: boolean;
}

// 백테스트 타입
export interface BacktestTrade {
  date: string;
  open_price: number;
  range_14min: number;
  target_price: number;
  entry_price: number | null;
  exit_price: number | null;
  atr: number;
  atr_pct: number;
  risk_level: string;
  buy_qty: number;
  invested_amount: number;
  profit_loss: number;
  profit_loss_pct: number;
  is_executed: boolean;
}

export interface BacktestResult {
  symbol: string;
  symbol_name: string;
  start_date: string;
  end_date: string;
  total_capital: number;
  k_value: number;
  total_trades: number;
  win_trades: number;
  loss_trades: number;
  no_entry_days: number;
  win_rate: number;
  total_profit_loss: number;
  total_return_pct: number;
  max_drawdown_pct: number;
  avg_profit_per_trade: number;
  trades: BacktestTrade[];
}

export interface KOptimizationResult {
  k_value: number;
  total_return_pct: number;
  win_rate: number;
  total_trades: number;
  max_drawdown_pct: number;
  total_profit_loss: number;
}

// API 함수들
export const api = {
  // 인증
  auth: {
    getToken: async () => {
      const response = await apiClient.post('/api/auth/token');
      return response.data;
    },
  },

  // 종목 검색
  stocks: {
    search: async (query: string, limit: number = 20): Promise<StockInfo[]> => {
      const response = await apiClient.post('/api/stocks/search', { query, limit });
      return response.data;
    },
    getInfo: async (code: string): Promise<StockInfo> => {
      const response = await apiClient.get(`/api/stocks/${code}/info`);
      return response.data;
    },
  },

  // 설정
  config: {
    get: async (): Promise<Config> => {
      const response = await apiClient.get('/api/config');
      return response.data;
    },
    update: async (config: Partial<{stock: StockConfig; trading: TradingConfig}>): Promise<Config> => {
      const response = await apiClient.put('/api/config', config);
      return response.data.config;
    },
    reset: async (): Promise<Config> => {
      const response = await apiClient.post('/api/config/reset');
      return response.data.config;
    },
  },

  // 매매
  trading: {
    getStatus: async (): Promise<TradingStatus> => {
      const response = await apiClient.get('/api/trading/status');
      return response.data;
    },
    start: async () => {
      const response = await apiClient.post('/api/trading/start');
      return response.data;
    },
    stop: async () => {
      const response = await apiClient.post('/api/trading/stop');
      return response.data;
    },
    getLogs: async (): Promise<{ logs: TradeLog[]; total: number }> => {
      const response = await apiClient.get('/api/trading/logs');
      return response.data;
    },
    deleteLogs: async (): Promise<{ success: boolean; message: string }> => {
      const response = await apiClient.delete('/api/trading/logs');
      return response.data;
    },
  },

  // 백테스트
  backtest: {
    run: async (params: {
      symbol: string;
      days?: number;
      total_capital?: number;
      k_value?: number;
    }): Promise<{ success: boolean; result: BacktestResult }> => {
      const response = await apiClient.post('/api/backtest/run', {
        symbol: params.symbol,
        days: params.days || 30,
        total_capital: params.total_capital || 3000000,
        k_value: params.k_value || 0.5,
      });
      return response.data;
    },
    optimizeK: async (params: {
      symbol: string;
      days?: number;
      total_capital?: number;
      k_min?: number;
      k_max?: number;
      k_step?: number;
    }): Promise<{ success: boolean; best_k: number; results: KOptimizationResult[] }> => {
      const response = await apiClient.post('/api/backtest/optimize-k', {
        symbol: params.symbol,
        days: params.days || 30,
        total_capital: params.total_capital || 3000000,
        k_min: params.k_min || 0.3,
        k_max: params.k_max || 0.8,
        k_step: params.k_step || 0.1,
      });
      return response.data;
    },
  },
};

export default api;


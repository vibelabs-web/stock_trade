/**
 * 백엔드 API 클라이언트
 * 멀티 종목 지원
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

// 멀티 종목 설정 아이템
export interface StockConfigItem {
  symbol: string;
  name: string;
  market: string;
  enabled: boolean;
  capital?: number;  // 종목별 투자금액 (0이면 균등 배분)
}

// 하위 호환용 단일 종목 설정
export interface StockConfig {
  symbol: string;
  name: string;
  market: string;
}

export interface Config {
  stock?: StockConfig;  // 하위 호환
  stocks: StockConfigItem[];  // 멀티 종목
  trading: TradingConfig;
  last_updated?: string;
}

export interface TradeLog {
  date: string;
  time: string;
  symbol: string;
  type?: 'buy' | 'sell';
  price: number | string;
  quantity: number;
  atr: number | string;
  total_amount?: number;
}

// 개별 종목 매매 상태
export interface StockTradingStatus {
  stock_code: string;
  stock_name: string;
  status: string;
  running: boolean;
  current_price?: number;
  target_price?: number;
  open_price?: number;
  range_14min?: number;
  atr?: number;
  atr_pct?: number;
  risk_level?: string;
  buy_qty?: number;
  bought?: boolean;
  buy_price?: number;
  sold?: boolean;
  sell_price?: number;
  profit_loss?: number;
  profit_loss_pct?: number;
}

// 전체 매매 상태 (멀티 종목)
export interface MultiTradingStatus {
  bot_running: boolean;
  running_count: number;
  total_count: number;
  stocks: { [code: string]: StockTradingStatus };
}

// 하위 호환용 단일 종목 상태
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

// 보유 주식 정보
export interface StockHolding {
  code: string;
  name: string;
  qty: number;
  avg_price: number;
  current_price: number;
  profit_loss: number;
  profit_loss_pct: number;
}

// 계좌 잔고 정보
export interface AccountBalance {
  success: boolean;
  balance: number;  // 예수금
  holdings: StockHolding[];  // 보유 주식
  total_stock_value: number;  // 주식 평가금액
  total_assets: number;  // 총 자산
  total_profit_loss: number;  // 총 평가손익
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

  // 계좌
  account: {
    getBalance: async (): Promise<AccountBalance> => {
      const response = await apiClient.get('/api/account/balance');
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
    update: async (config: Partial<{
      stock?: StockConfig;
      stocks?: StockConfigItem[];
      trading?: TradingConfig
    }>): Promise<Config> => {
      const response = await apiClient.put('/api/config', config);
      return response.data.config;
    },
    reset: async (): Promise<Config> => {
      const response = await apiClient.post('/api/config/reset');
      return response.data.config;
    },
    // 종목 추가
    addStock: async (stock: StockConfigItem): Promise<{ success: boolean; stocks: StockConfigItem[] }> => {
      const response = await apiClient.post('/api/config/stocks/add', stock);
      return response.data;
    },
    // 종목 삭제
    removeStock: async (symbol: string): Promise<{ success: boolean; stocks: StockConfigItem[] }> => {
      const response = await apiClient.delete(`/api/config/stocks/${symbol}`);
      return response.data;
    },
    // 종목 활성화/비활성화
    toggleStock: async (symbol: string, enabled: boolean): Promise<{ success: boolean; stocks: StockConfigItem[] }> => {
      const response = await apiClient.patch(`/api/config/stocks/${symbol}/toggle`, null, {
        params: { enabled }
      });
      return response.data;
    },
  },

  // 매매
  trading: {
    getStatus: async (): Promise<MultiTradingStatus> => {
      const response = await apiClient.get('/api/trading/status');
      return response.data;
    },
    getStockStatus: async (stockCode: string): Promise<StockTradingStatus> => {
      const response = await apiClient.get(`/api/trading/status/${stockCode}`);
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
    // 동적 종목 추가 (매매 중)
    addStockDynamic: async (symbol: string, name: string): Promise<{
      success: boolean;
      message: string;
      capital_per_stock?: number;
    }> => {
      const response = await apiClient.post('/api/trading/add-stock', { symbol, name });
      return response.data;
    },
    // 동적 종목 제거 (매매 중)
    removeStockDynamic: async (symbol: string): Promise<{ success: boolean; message: string }> => {
      const response = await apiClient.delete(`/api/trading/remove-stock/${symbol}`);
      return response.data;
    },
    // 단일 종목 시작
    startSingle: async (symbol: string): Promise<{
      success: boolean;
      message: string;
      capital?: number;
    }> => {
      const response = await apiClient.post(`/api/trading/start/${symbol}`);
      return response.data;
    },
    // 단일 종목 중지
    stopSingle: async (symbol: string): Promise<{ success: boolean; message: string }> => {
      const response = await apiClient.post(`/api/trading/stop/${symbol}`);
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

'use client';

import { useState, useEffect } from 'react';
import useSWR from 'swr';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { SettingsModal } from '@/components/settings-modal';
import { api, Config, TradeLog, MultiTradingStatus, StockTradingStatus, AccountBalance } from '@/lib/api';
import { formatCurrency, formatNumber } from '@/lib/utils';
import { Settings, Play, Square, RefreshCw, TrendingUp, BarChart3, Trash2, Circle, Wallet, AlertCircle } from 'lucide-react';
import { BacktestModal } from '@/components/backtest-modal';

// 개별 종목 상태 카드 컴포넌트
function StockStatusCard({
  status,
  onStart,
  onStop,
  isLoading
}: {
  status: StockTradingStatus;
  onStart: (symbol: string) => void;
  onStop: (symbol: string) => void;
  isLoading?: boolean;
}) {
  const getStatusColor = () => {
    if (status.sold) return 'border-green-500 bg-green-50 dark:bg-green-950/20';
    if (status.bought) return 'border-blue-500 bg-blue-50 dark:bg-blue-950/20';
    return 'border-gray-200';
  };

  const getStatusBadge = () => {
    if (status.sold) return { text: '매도 완료', color: 'bg-green-500' };
    if (status.bought) return { text: '보유 중', color: 'bg-blue-500' };
    if (status.running) return { text: '감시 중', color: 'bg-yellow-500' };
    return { text: '대기', color: 'bg-gray-400' };
  };

  const badge = getStatusBadge();

  return (
    <div className={`p-4 rounded-lg border-2 ${getStatusColor()}`}>
      {/* 헤더 */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-3">
          <div>
            <p className="font-bold text-lg">{status.stock_name}</p>
            <p className="text-sm text-muted-foreground">{status.stock_code}</p>
          </div>
          <span className={`px-2 py-0.5 text-xs text-white rounded-full ${badge.color}`}>
            {badge.text}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <p className="text-sm text-muted-foreground mr-2">{status.status}</p>
          {status.running ? (
            <Button
              size="sm"
              variant="destructive"
              onClick={() => onStop(status.stock_code)}
              disabled={isLoading}
            >
              <Square className="h-3 w-3 mr-1" />
              중지
            </Button>
          ) : (
            <Button
              size="sm"
              onClick={() => onStart(status.stock_code)}
              disabled={isLoading}
            >
              <Play className="h-3 w-3 mr-1" />
              시작
            </Button>
          )}
        </div>
      </div>

      {/* 가격 정보 */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
        <div className="p-2 rounded bg-muted/50">
          <p className="text-xs text-muted-foreground">현재가</p>
          <p className="font-semibold">{status.current_price ? formatCurrency(status.current_price) : '-'}</p>
        </div>
        <div className="p-2 rounded bg-muted/50">
          <p className="text-xs text-muted-foreground">목표 매수가</p>
          <p className="font-semibold text-red-600">{status.target_price ? formatCurrency(status.target_price) : '-'}</p>
        </div>
        <div className="p-2 rounded bg-muted/50">
          <p className="text-xs text-muted-foreground">14분 변동폭</p>
          <p className="font-semibold">{status.range_14min ? formatCurrency(status.range_14min) : '-'}</p>
        </div>
        <div className="p-2 rounded bg-muted/50">
          <p className="text-xs text-muted-foreground">ATR / 리스크</p>
          <p className="font-semibold">
            {status.atr_pct ? `${status.atr_pct.toFixed(2)}%` : '-'} / {status.risk_level || '-'}
          </p>
        </div>
      </div>

      {/* 매수 정보 */}
      {status.bought && (
        <div className="mt-3 p-3 rounded bg-blue-100 dark:bg-blue-900/30 border border-blue-200 dark:border-blue-800">
          <div className="flex justify-between items-center">
            <div>
              <p className="text-sm font-medium">매수 완료</p>
              <p className="text-xs text-muted-foreground">
                {status.buy_qty}주 @ {formatCurrency(status.buy_price || 0)}
              </p>
            </div>
            {status.profit_loss !== undefined && (
              <div className="text-right">
                <p className={`font-bold ${status.profit_loss >= 0 ? 'text-red-600' : 'text-blue-600'}`}>
                  {status.profit_loss >= 0 ? '+' : ''}{formatCurrency(status.profit_loss)}
                </p>
                <p className={`text-xs ${status.profit_loss_pct && status.profit_loss_pct >= 0 ? 'text-red-600' : 'text-blue-600'}`}>
                  ({status.profit_loss_pct?.toFixed(2)}%)
                </p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* 매도 완료 정보 */}
      {status.sold && (
        <div className="mt-3 p-3 rounded bg-green-100 dark:bg-green-900/30 border border-green-200 dark:border-green-800">
          <div className="flex justify-between items-center">
            <div>
              <p className="text-sm font-medium text-green-700 dark:text-green-400">매도 완료</p>
              <p className="text-xs text-muted-foreground">
                매도가: {formatCurrency(status.sell_price || 0)}
              </p>
            </div>
            <div className="text-right">
              <p className={`font-bold ${(status.profit_loss || 0) >= 0 ? 'text-red-600' : 'text-blue-600'}`}>
                {(status.profit_loss || 0) >= 0 ? '+' : ''}{formatCurrency(status.profit_loss || 0)}
              </p>
              <p className={`text-xs ${(status.profit_loss_pct || 0) >= 0 ? 'text-red-600' : 'text-blue-600'}`}>
                ({(status.profit_loss_pct || 0).toFixed(2)}%)
              </p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default function Home() {
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [backtestOpen, setBacktestOpen] = useState(false);
  const [config, setConfig] = useState<Config | null>(null);
  
  // SWR을 사용한 데이터 페칭
  const { data: configData, mutate: mutateConfig } = useSWR('/api/config', api.config.get);
  const { data: tradingStatus, mutate: mutateStatus } = useSWR<MultiTradingStatus>(
    '/api/trading/status',
    api.trading.getStatus,
    { refreshInterval: 2000 } // 2초마다 갱신
  );

  // 백테스트용 선택된 종목
  const [selectedStock, setSelectedStock] = useState<{ symbol: string; name: string } | null>(null);
  const { data: logsData, mutate: mutateLogs } = useSWR('/api/trading/logs', api.trading.getLogs);

  // 계좌 잔고 조회
  const { data: accountData, error: accountError, mutate: mutateAccount } = useSWR<AccountBalance>(
    '/api/account/balance',
    api.account.getBalance,
    { refreshInterval: 30000 } // 30초마다 갱신
  );

  useEffect(() => {
    if (configData) {
      setConfig(configData);
      // 첫 번째 활성화된 종목을 백테스트 기본 종목으로 설정
      const enabledStock = configData.stocks?.find(s => s.enabled);
      if (enabledStock && !selectedStock) {
        setSelectedStock({ symbol: enabledStock.symbol, name: enabledStock.name });
      }
    }
  }, [configData, selectedStock]);

  const handleStopTrading = async () => {
    try {
      await api.trading.stop();
      mutateStatus();
    } catch (error) {
      alert('매매 중지 실패');
    }
  };

  // 단일 종목 시작
  const [singleLoading, setSingleLoading] = useState<string | null>(null);

  const handleStartSingle = async (symbol: string) => {
    setSingleLoading(symbol);
    try {
      await api.trading.startSingle(symbol);
      mutateStatus();
    } catch (error: unknown) {
      const errorMessage = error instanceof Error ? error.message : '종목 시작 실패';
      alert(errorMessage);
    } finally {
      setSingleLoading(null);
    }
  };

  // 단일 종목 중지
  const handleStopSingle = async (symbol: string) => {
    setSingleLoading(symbol);
    try {
      await api.trading.stopSingle(symbol);
      mutateStatus();
    } catch (error: unknown) {
      const errorMessage = error instanceof Error ? error.message : '종목 중지 실패';
      alert(errorMessage);
    } finally {
      setSingleLoading(null);
    }
  };

  // 하나라도 실행 중이면 true
  const isRunning = (tradingStatus?.running_count || 0) > 0;

  return (
    <main className="min-h-screen bg-gradient-to-b from-gray-50 to-gray-100 dark:from-gray-900 dark:to-gray-800">
      <div className="container mx-auto p-6 max-w-7xl">
        {/* 헤더 */}
        <div className="flex justify-between items-center mb-8">
          <div>
            <h1 className="text-4xl font-bold tracking-tight">
              📈 한국투자증권 자동매매
            </h1>
            <p className="text-muted-foreground mt-2">
              모의투자 변동성 돌파 전략
            </p>
          </div>
          <div className="flex gap-2">
            <Button variant="outline" size="icon" onClick={() => setSettingsOpen(true)}>
              <Settings className="h-5 w-5" />
            </Button>
            <Button variant="outline" size="icon" onClick={() => mutateLogs()}>
              <RefreshCw className="h-5 w-5" />
            </Button>
          </div>
        </div>

        {/* 계좌 잔고 카드 */}
        <Card className="mb-6 border-2 border-yellow-500/30 bg-gradient-to-r from-yellow-50/50 to-orange-50/50 dark:from-yellow-950/20 dark:to-orange-950/20">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between">
              <CardTitle className="flex items-center gap-2">
                <Wallet className="h-5 w-5 text-yellow-600" />
                계좌 잔고
              </CardTitle>
              <Button variant="ghost" size="sm" onClick={() => mutateAccount()}>
                <RefreshCw className="h-4 w-4" />
              </Button>
            </div>
          </CardHeader>
          <CardContent>
            {accountError ? (
              <div className="flex items-center gap-2 text-orange-600 dark:text-orange-400">
                <AlertCircle className="h-4 w-4" />
                <span className="text-sm">잔고 조회 실패 - API 인증을 확인하세요</span>
              </div>
            ) : !accountData ? (
              <p className="text-muted-foreground">로딩 중...</p>
            ) : (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="p-3 rounded-lg bg-white/50 dark:bg-black/20 border">
                  <p className="text-xs text-muted-foreground mb-1">예수금</p>
                  <p className="text-xl font-bold text-yellow-600 dark:text-yellow-400">
                    {formatCurrency(accountData.balance)}
                  </p>
                </div>
                <div className="p-3 rounded-lg bg-white/50 dark:bg-black/20 border">
                  <p className="text-xs text-muted-foreground mb-1">주식 평가</p>
                  <p className="text-xl font-bold text-blue-600 dark:text-blue-400">
                    {formatCurrency(accountData.total_stock_value)}
                  </p>
                </div>
                <div className="p-3 rounded-lg bg-white/50 dark:bg-black/20 border">
                  <p className="text-xs text-muted-foreground mb-1">총 자산</p>
                  <p className="text-xl font-bold">
                    {formatCurrency(accountData.total_assets)}
                  </p>
                </div>
                <div className="p-3 rounded-lg bg-white/50 dark:bg-black/20 border">
                  <p className="text-xs text-muted-foreground mb-1">평가 손익</p>
                  <p className={`text-xl font-bold ${accountData.total_profit_loss >= 0 ? 'text-red-600' : 'text-blue-600'}`}>
                    {accountData.total_profit_loss >= 0 ? '+' : ''}{formatCurrency(accountData.total_profit_loss)}
                  </p>
                </div>
              </div>
            )}

            {/* 보유 주식 목록 */}
            {accountData && accountData.holdings && accountData.holdings.length > 0 && (
              <div className="mt-4 pt-4 border-t">
                <p className="text-xs text-muted-foreground mb-2">보유 주식</p>
                <div className="space-y-2">
                  {accountData.holdings.map((holding) => (
                    <div key={holding.code} className="flex items-center justify-between p-2 rounded bg-white/30 dark:bg-black/10">
                      <div>
                        <p className="font-medium text-sm">{holding.name}</p>
                        <p className="text-xs text-muted-foreground">{holding.code} · {holding.qty}주</p>
                      </div>
                      <div className="text-right">
                        <p className="text-sm font-medium">{formatCurrency(holding.current_price * holding.qty)}</p>
                        <p className={`text-xs ${holding.profit_loss >= 0 ? 'text-red-600' : 'text-blue-600'}`}>
                          {holding.profit_loss >= 0 ? '+' : ''}{formatCurrency(holding.profit_loss)} ({holding.profit_loss_pct.toFixed(2)}%)
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>

        {/* 현재 설정 카드 */}
        {config && (
          <Card className="mb-6 border-2 border-primary/20">
            <CardHeader className="pb-3">
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <TrendingUp className="h-5 w-5" />
                    현재 설정
                  </CardTitle>
                  <CardDescription>
                    {config.stocks?.length || 0}개 종목 · 활성 {config.stocks?.filter(s => s.enabled).length || 0}개
                  </CardDescription>
                </div>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setBacktestOpen(true)}
                    disabled={!selectedStock}
                  >
                    <BarChart3 className="h-4 w-4 mr-2" />
                    백테스트
                  </Button>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setSettingsOpen(true)}
                  >
                    <Settings className="h-4 w-4 mr-2" />
                    설정 변경
                  </Button>
                </div>
              </div>
            </CardHeader>
            <CardContent>
              {/* 종목 리스트 */}
              <div className="mb-4">
                <p className="text-xs text-muted-foreground mb-2">등록 종목</p>
                <div className="flex flex-wrap gap-2">
                  {config.stocks?.map((stock) => {
                    // 종목별 자본금 계산
                    const enabledStocks = config.stocks?.filter(s => s.enabled) || [];
                    const individualSum = enabledStocks.reduce((sum, s) => sum + (s.capital || 0), 0);
                    const noCapitalCount = enabledStocks.filter(s => !s.capital || s.capital <= 0).length;
                    const remaining = config.trading.total_capital - individualSum;
                    const equalShare = noCapitalCount > 0 && remaining > 0 ? Math.floor(remaining / noCapitalCount) : 0;
                    const stockCapital = stock.capital && stock.capital > 0 ? stock.capital : equalShare;

                    return (
                      <div
                        key={stock.symbol}
                        className={`px-3 py-2 rounded-lg border cursor-pointer transition-all ${
                          stock.enabled
                            ? 'bg-primary/5 border-primary/30 hover:border-primary/50'
                            : 'bg-muted/50 opacity-60'
                        } ${selectedStock?.symbol === stock.symbol ? 'ring-2 ring-primary' : ''}`}
                        onClick={() => stock.enabled && setSelectedStock({ symbol: stock.symbol, name: stock.name })}
                      >
                        <div className="flex items-center gap-2">
                          <Circle className={`h-2 w-2 ${stock.enabled ? 'fill-green-500 text-green-500' : 'fill-gray-400 text-gray-400'}`} />
                          <span className={`font-medium ${!stock.enabled ? 'line-through' : ''}`}>
                            {stock.name}
                          </span>
                        </div>
                        <p className="text-xs text-muted-foreground mt-0.5">
                          {stock.symbol} · {stock.enabled
                            ? (stock.capital && stock.capital > 0
                                ? `${formatCurrency(stockCapital)} (개별)`
                                : formatCurrency(stockCapital))
                            : '비활성'}
                        </p>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* 매매 설정 요약 */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="p-4 rounded-lg bg-green-50 dark:bg-green-950/20 border">
                  <p className="text-xs text-muted-foreground mb-1">설정 투자금</p>
                  <p className="text-xl font-bold text-green-600 dark:text-green-400">
                    {formatCurrency(config.trading.total_capital)}
                  </p>
                  <p className="text-xs text-muted-foreground mt-1">
                    종목당 {formatCurrency(Math.floor(config.trading.total_capital / (config.stocks?.filter(s => s.enabled).length || 1)))}
                  </p>
                  {accountData && config.trading.total_capital !== accountData.balance && (
                    <p className="text-xs text-orange-500 mt-1">
                      ⚠️ 예수금과 다름 ({formatCurrency(accountData.balance)})
                    </p>
                  )}
                </div>
                <div className="p-4 rounded-lg bg-blue-50 dark:bg-blue-950/20 border">
                  <p className="text-xs text-muted-foreground mb-1">K값 / 모드</p>
                  <p className="text-xl font-bold text-blue-600 dark:text-blue-400">
                    {config.trading.k_value}
                  </p>
                  <p className="text-sm text-muted-foreground mt-1">
                    {config.trading.test_mode ? '🛠 테스트' : '🚀 실전'}
                  </p>
                </div>
                <div className="p-4 rounded-lg bg-purple-50 dark:bg-purple-950/20 border">
                  <p className="text-xs text-muted-foreground mb-1">익절 설정</p>
                  <p className="text-xl font-bold text-purple-600 dark:text-purple-400">
                    {config.trading.take_profit_type === 'range'
                      ? `변동폭 x${config.trading.take_profit_multiplier}`
                      : `+${config.trading.take_profit_pct}%`}
                  </p>
                  <p className="text-sm text-muted-foreground mt-1">
                    {config.trading.take_profit_type === 'range' ? '변동폭 비례' : '고정 비율'}
                  </p>
                </div>
              </div>
            </CardContent>
          </Card>
        )}

        {/* 매매 컨트롤 */}
        <Card className="mb-6">
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle>매매 상태</CardTitle>
                <CardDescription>
                  {tradingStatus?.running_count && tradingStatus.running_count > 0
                    ? `${tradingStatus.running_count}/${tradingStatus?.total_count || 0}개 종목 실행 중`
                    : '종목별로 시작 버튼을 눌러 매매를 시작하세요'}
                </CardDescription>
              </div>
              {/* 전체 중지 버튼 (실행 중인 종목이 있을 때만 표시) */}
              {tradingStatus?.running_count && tradingStatus.running_count > 0 && (
                <Button
                  size="lg"
                  variant="destructive"
                  onClick={handleStopTrading}
                >
                  <Square className="mr-2 h-5 w-5" />
                  전체 중지
                </Button>
              )}
            </div>
          </CardHeader>
          <CardContent>
            {/* 멀티 종목 상태 - 설정된 종목 모두 표시 */}
            {config?.stocks && config.stocks.filter(s => s.enabled).length > 0 ? (
              <div className="space-y-4">
                {config.stocks.filter(s => s.enabled).map((stock) => {
                  // tradingStatus에서 해당 종목 상태 가져오기
                  const stockStatus: StockTradingStatus = tradingStatus?.stocks?.[stock.symbol] || {
                    stock_code: stock.symbol,
                    stock_name: stock.name,
                    status: '대기',
                    running: false,
                  };
                  return (
                    <StockStatusCard
                      key={stock.symbol}
                      status={stockStatus}
                      onStart={handleStartSingle}
                      onStop={handleStopSingle}
                      isLoading={singleLoading === stock.symbol}
                    />
                  );
                })}
              </div>
            ) : (
              <p className="text-center text-muted-foreground py-8">
                설정에서 종목을 추가해주세요
              </p>
            )}
          </CardContent>
        </Card>

        {/* 매매 기록 */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <div>
                <CardTitle>매매 기록</CardTitle>
                <CardDescription>
                  총 {logsData?.total || 0}건의 매매 기록
                </CardDescription>
              </div>
              {logsData && logsData.logs.length > 0 && (
                <Button
                  variant="outline"
                  size="sm"
                  className="text-red-500 hover:text-red-600 hover:bg-red-50"
                  onClick={async () => {
                    if (confirm('모든 매매 기록을 삭제하시겠습니까?')) {
                      try {
                        await api.trading.deleteLogs();
                        mutateLogs();
                      } catch (error) {
                        console.error('삭제 실패:', error);
                      }
                    }
                  }}
                >
                  <Trash2 className="h-4 w-4 mr-1" />
                  기록 삭제
                </Button>
              )}
            </div>
          </CardHeader>
          <CardContent>
            {logsData && logsData.logs.length > 0 ? (
              <div className="rounded-md border">
                <table className="w-full">
                  <thead>
                    <tr className="border-b bg-muted/50">
                      <th className="p-3 text-left">날짜</th>
                      <th className="p-3 text-left">시간</th>
                      <th className="p-3 text-left">종목코드</th>
                      <th className="p-3 text-right">매수가격</th>
                      <th className="p-3 text-right">수량</th>
                      <th className="p-3 text-right">투자금액</th>
                      <th className="p-3 text-right">ATR</th>
                    </tr>
                  </thead>
                  <tbody>
                    {logsData.logs.map((log: TradeLog, idx: number) => (
                      <tr key={idx} className="border-b">
                        <td className="p-3">{log.date}</td>
                        <td className="p-3">{log.time}</td>
                        <td className="p-3 font-mono">{log.symbol}</td>
                        <td className="p-3 text-right">
                          {typeof log.price === 'number' ? formatCurrency(log.price) : log.price}
                        </td>
                        <td className="p-3 text-right">{formatNumber(log.quantity)}</td>
                        <td className="p-3 text-right font-semibold">
                          {formatCurrency(log.total_amount || 0)}
                        </td>
                        <td className="p-3 text-right text-sm text-muted-foreground">
                          {typeof log.atr === 'number' ? formatNumber(log.atr) : log.atr}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-center text-muted-foreground py-8">
                매매 기록이 없습니다
              </p>
            )}
          </CardContent>
        </Card>

        {/* 설정 모달 */}
        <SettingsModal
          open={settingsOpen}
          onOpenChange={setSettingsOpen}
          currentConfig={config}
          onSave={(newConfig) => {
            setConfig(newConfig);
            mutateConfig();
          }}
          isBotRunning={isRunning}
        />

        {/* 백테스트 모달 */}
        {selectedStock && (
          <BacktestModal
            open={backtestOpen}
            onOpenChange={setBacktestOpen}
            symbol={selectedStock.symbol}
            symbolName={selectedStock.name}
          />
        )}
      </div>
    </main>
  );
}


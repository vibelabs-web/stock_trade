'use client';

import { useState, useEffect } from 'react';
import useSWR from 'swr';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { SettingsModal } from '@/components/settings-modal';
import { api, Config, TradeLog, TradingStatus } from '@/lib/api';
import { formatCurrency, formatNumber } from '@/lib/utils';
import { Settings, Play, Square, RefreshCw, TrendingUp, BarChart3, Trash2 } from 'lucide-react';
import { BacktestModal } from '@/components/backtest-modal';

export default function Home() {
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [backtestOpen, setBacktestOpen] = useState(false);
  const [config, setConfig] = useState<Config | null>(null);
  
  // SWR을 사용한 데이터 페칭
  const { data: configData, mutate: mutateConfig } = useSWR('/api/config', api.config.get);
  const { data: tradingStatus, mutate: mutateStatus } = useSWR(
    '/api/trading/status',
    api.trading.getStatus,
    { refreshInterval: 2000 } // 2초마다 갱신
  );
  const { data: logsData, mutate: mutateLogs } = useSWR('/api/trading/logs', api.trading.getLogs);

  useEffect(() => {
    if (configData) {
      setConfig(configData);
    }
  }, [configData]);

  const handleStartTrading = async () => {
    try {
      await api.trading.start();
      mutateStatus();
    } catch (error) {
      alert('매매 시작 실패');
    }
  };

  const handleStopTrading = async () => {
    try {
      await api.trading.stop();
      mutateStatus();
    } catch (error) {
      alert('매매 중지 실패');
    }
  };

  const isRunning = tradingStatus?.bot_running || false;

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
                  <CardDescription>선택된 종목 및 매매 설정</CardDescription>
                </div>
                <div className="flex gap-2">
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={() => setBacktestOpen(true)}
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
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="p-4 rounded-lg bg-primary/5 border">
                  <p className="text-xs text-muted-foreground mb-1">선택 종목</p>
                  <p className="text-xl font-bold">{config.stock.name}</p>
                  <p className="text-sm text-muted-foreground mt-1">
                    {config.stock.symbol} · {config.stock.market}
                  </p>
                </div>
                <div className="p-4 rounded-lg bg-green-50 dark:bg-green-950/20 border">
                  <p className="text-xs text-muted-foreground mb-1">총 투자금</p>
                  <p className="text-xl font-bold text-green-600 dark:text-green-400">
                    {formatCurrency(config.trading.total_capital)}
                  </p>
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
              </div>
            </CardContent>
          </Card>
        )}

        {/* 매매 컨트롤 */}
        <Card className="mb-6">
          <CardHeader>
            <CardTitle>매매 상태</CardTitle>
            <CardDescription>자동매매 시작/중지</CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex justify-between items-center mb-4">
              <div>
                <p className="text-2xl font-bold">
                  {tradingStatus?.status || '대기'}
                </p>
                {tradingStatus?.current_price && (
                  <p className="text-sm text-muted-foreground">
                    현재가: {formatCurrency(tradingStatus.current_price)}
                  </p>
                )}
              </div>
              <div className="flex gap-2">
                <Button
                  size="lg"
                  onClick={handleStartTrading}
                  disabled={isRunning}
                >
                  <Play className="mr-2 h-5 w-5" />
                  자동매매 시작
                </Button>
                <Button
                  size="lg"
                  variant="destructive"
                  onClick={handleStopTrading}
                  disabled={!isRunning}
                >
                  <Square className="mr-2 h-5 w-5" />
                  중지
                </Button>
              </div>
            </div>

            {/* 상세 매매 정보 */}
            {isRunning && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 pt-4 border-t">
                <div className="p-3 rounded-lg bg-yellow-50 dark:bg-yellow-950/20 border">
                  <p className="text-xs text-muted-foreground mb-1">시가</p>
                  <p className="text-lg font-semibold">
                    {tradingStatus?.open_price ? formatCurrency(tradingStatus.open_price) : '-'}
                  </p>
                </div>
                <div className="p-3 rounded-lg bg-purple-50 dark:bg-purple-950/20 border">
                  <p className="text-xs text-muted-foreground mb-1">14분 변동폭</p>
                  <p className="text-lg font-semibold">
                    {tradingStatus?.range_14min ? formatCurrency(tradingStatus.range_14min) : '-'}
                  </p>
                </div>
                <div className="p-3 rounded-lg bg-red-50 dark:bg-red-950/20 border">
                  <p className="text-xs text-muted-foreground mb-1">목표 매수가</p>
                  <p className="text-lg font-bold text-red-600 dark:text-red-400">
                    {tradingStatus?.target_price ? formatCurrency(tradingStatus.target_price) : '-'}
                  </p>
                </div>
                <div className="p-3 rounded-lg bg-blue-50 dark:bg-blue-950/20 border">
                  <p className="text-xs text-muted-foreground mb-1">현재가</p>
                  <p className="text-lg font-bold text-blue-600 dark:text-blue-400">
                    {tradingStatus?.current_price ? formatCurrency(tradingStatus.current_price) : '-'}
                  </p>
                </div>
              </div>
            )}

            {/* ATR 리스크 정보 */}
            {isRunning && tradingStatus?.risk_level && (
              <div className="mt-4 p-4 rounded-lg bg-muted/50 border">
                <p className="text-sm font-medium mb-2">ATR 리스크 분석</p>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
                  <div>
                    <span className="text-muted-foreground">ATR:</span>{' '}
                    <span className="font-medium">
                      {tradingStatus.atr ? formatNumber(tradingStatus.atr) : '-'}
                    </span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">ATR%:</span>{' '}
                    <span className="font-medium">
                      {tradingStatus.atr_pct ? `${tradingStatus.atr_pct.toFixed(2)}%` : '-'}
                    </span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">리스크:</span>{' '}
                    <span className="font-medium">{tradingStatus.risk_level}</span>
                  </div>
                  <div>
                    <span className="text-muted-foreground">매수 예정:</span>{' '}
                    <span className="font-bold">{tradingStatus.buy_qty || 0}주</span>
                  </div>
                </div>
              </div>
            )}

            {/* 매수 완료 표시 */}
            {tradingStatus?.bought && (
              <div className="mt-4 p-4 rounded-lg bg-green-100 dark:bg-green-950/30 border border-green-300 dark:border-green-800">
                <p className="text-green-700 dark:text-green-400 font-bold text-center">
                  매수 완료! {tradingStatus.buy_qty}주 @ {formatCurrency(tradingStatus.current_price || 0)}
                </p>
              </div>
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
                        <td className="p-3 text-right">{formatCurrency(log.price)}</td>
                        <td className="p-3 text-right">{formatNumber(log.quantity)}</td>
                        <td className="p-3 text-right font-semibold">
                          {formatCurrency(log.total_amount)}
                        </td>
                        <td className="p-3 text-right text-sm text-muted-foreground">
                          {formatNumber(log.atr)}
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
        />

        {/* 백테스트 모달 */}
        {config && (
          <BacktestModal
            open={backtestOpen}
            onOpenChange={setBacktestOpen}
            symbol={config.stock.symbol}
            symbolName={config.stock.name}
          />
        )}
      </div>
    </main>
  );
}


'use client';

import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { api, BacktestResult, KOptimizationResult } from '@/lib/api';
import { formatCurrency, formatNumber } from '@/lib/utils';
import { BarChart3, TrendingUp, TrendingDown, Target, Loader2 } from 'lucide-react';

interface BacktestModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  symbol: string;
  symbolName: string;
}

export function BacktestModal({ open, onOpenChange, symbol, symbolName }: BacktestModalProps) {
  const [days, setDays] = useState(30);
  const [capital, setCapital] = useState(3000000);
  const [kValue, setKValue] = useState(0.5);
  const [loading, setLoading] = useState(false);
  const [optimizing, setOptimizing] = useState(false);
  const [result, setResult] = useState<BacktestResult | null>(null);
  const [kResults, setKResults] = useState<KOptimizationResult[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleRunBacktest = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    setKResults(null);

    try {
      const response = await api.backtest.run({
        symbol,
        days,
        total_capital: capital,
        k_value: kValue,
      });
      setResult(response.result);
    } catch (err: unknown) {
      const errorMessage = err instanceof Error ? err.message : '백테스트 실행 실패';
      setError(errorMessage);
    } finally {
      setLoading(false);
    }
  };

  const handleOptimizeK = async () => {
    setOptimizing(true);
    setError(null);
    setKResults(null);

    try {
      const response = await api.backtest.optimizeK({
        symbol,
        days,
        total_capital: capital,
      });
      setKResults(response.results);
      if (response.best_k) {
        setKValue(response.best_k);
      }
    } catch (err: unknown) {
      const errorMessage = err instanceof Error ? err.message : 'K값 최적화 실패';
      setError(errorMessage);
    } finally {
      setOptimizing(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <BarChart3 className="h-5 w-5" />
            백테스트 - {symbolName} ({symbol})
          </DialogTitle>
          <DialogDescription>
            과거 데이터로 래리 윌리엄스 변동성 돌파 전략을 시뮬레이션합니다
          </DialogDescription>
        </DialogHeader>

        {/* 설정 영역 */}
        <div className="grid grid-cols-3 gap-4 py-4">
          <div className="space-y-2">
            <Label>테스트 기간 (일)</Label>
            <Input
              type="number"
              value={days}
              onChange={(e) => setDays(Number(e.target.value))}
              min={7}
              max={60}
            />
          </div>
          <div className="space-y-2">
            <Label>투자금</Label>
            <Input
              type="number"
              value={capital}
              onChange={(e) => setCapital(Number(e.target.value))}
              min={100000}
              step={100000}
            />
          </div>
          <div className="space-y-2">
            <Label>K값</Label>
            <Input
              type="number"
              value={kValue}
              onChange={(e) => setKValue(Number(e.target.value))}
              min={0.1}
              max={1.0}
              step={0.1}
            />
          </div>
        </div>

        {/* 버튼 영역 */}
        <div className="flex gap-2">
          <Button onClick={handleRunBacktest} disabled={loading || optimizing}>
            {loading && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
            백테스트 실행
          </Button>
          <Button variant="outline" onClick={handleOptimizeK} disabled={loading || optimizing}>
            {optimizing && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
            <Target className="mr-2 h-4 w-4" />
            최적 K값 탐색
          </Button>
        </div>

        {/* 에러 표시 */}
        {error && (
          <div className="p-4 rounded-lg bg-red-100 dark:bg-red-950/30 border border-red-300 dark:border-red-800">
            <p className="text-red-700 dark:text-red-400">{error}</p>
          </div>
        )}

        {/* K값 최적화 결과 */}
        {kResults && (
          <div className="space-y-3">
            <h3 className="font-semibold">K값 최적화 결과</h3>
            <div className="rounded-md border overflow-hidden">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b bg-muted/50">
                    <th className="p-2 text-left">K값</th>
                    <th className="p-2 text-right">수익률</th>
                    <th className="p-2 text-right">승률</th>
                    <th className="p-2 text-right">거래 수</th>
                    <th className="p-2 text-right">최대 낙폭</th>
                    <th className="p-2 text-right">총 손익</th>
                  </tr>
                </thead>
                <tbody>
                  {kResults.map((r, idx) => (
                    <tr
                      key={r.k_value}
                      className={`border-b ${idx === 0 ? 'bg-green-50 dark:bg-green-950/20' : ''}`}
                    >
                      <td className="p-2 font-medium">
                        {r.k_value}
                        {idx === 0 && <span className="ml-2 text-xs text-green-600">BEST</span>}
                      </td>
                      <td className={`p-2 text-right font-medium ${r.total_return_pct >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                        {r.total_return_pct >= 0 ? '+' : ''}{r.total_return_pct}%
                      </td>
                      <td className="p-2 text-right">{r.win_rate}%</td>
                      <td className="p-2 text-right">{r.total_trades}</td>
                      <td className="p-2 text-right text-red-600">-{r.max_drawdown_pct}%</td>
                      <td className={`p-2 text-right ${r.total_profit_loss >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                        {formatCurrency(r.total_profit_loss)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* 백테스트 결과 */}
        {result && (
          <div className="space-y-4">
            {/* 요약 카드 */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div className="p-3 rounded-lg bg-muted/50 border">
                <p className="text-xs text-muted-foreground">총 수익률</p>
                <p className={`text-xl font-bold ${result.total_return_pct >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                  {result.total_return_pct >= 0 ? '+' : ''}{result.total_return_pct}%
                </p>
              </div>
              <div className="p-3 rounded-lg bg-muted/50 border">
                <p className="text-xs text-muted-foreground">승률</p>
                <p className="text-xl font-bold">{result.win_rate}%</p>
              </div>
              <div className="p-3 rounded-lg bg-muted/50 border">
                <p className="text-xs text-muted-foreground">총 손익</p>
                <p className={`text-xl font-bold ${result.total_profit_loss >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                  {formatCurrency(result.total_profit_loss)}
                </p>
              </div>
              <div className="p-3 rounded-lg bg-muted/50 border">
                <p className="text-xs text-muted-foreground">최대 낙폭</p>
                <p className="text-xl font-bold text-red-600">-{result.max_drawdown_pct}%</p>
              </div>
            </div>

            {/* 상세 정보 */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
              <div>
                <span className="text-muted-foreground">기간:</span>{' '}
                <span className="font-medium">{result.start_date} ~ {result.end_date}</span>
              </div>
              <div>
                <span className="text-muted-foreground">거래 수:</span>{' '}
                <span className="font-medium">{result.total_trades}회</span>
              </div>
              <div className="flex items-center gap-1">
                <TrendingUp className="h-4 w-4 text-green-600" />
                <span className="text-muted-foreground">수익:</span>{' '}
                <span className="font-medium text-green-600">{result.win_trades}회</span>
              </div>
              <div className="flex items-center gap-1">
                <TrendingDown className="h-4 w-4 text-red-600" />
                <span className="text-muted-foreground">손실:</span>{' '}
                <span className="font-medium text-red-600">{result.loss_trades}회</span>
              </div>
            </div>

            {/* 거래 내역 테이블 */}
            <div className="space-y-2">
              <h3 className="font-semibold">거래 내역</h3>
              <div className="rounded-md border max-h-[300px] overflow-y-auto">
                <table className="w-full text-sm">
                  <thead className="sticky top-0 bg-background">
                    <tr className="border-b bg-muted/50">
                      <th className="p-2 text-left">날짜</th>
                      <th className="p-2 text-right">시가</th>
                      <th className="p-2 text-right">목표가</th>
                      <th className="p-2 text-right">매수가</th>
                      <th className="p-2 text-right">매도가</th>
                      <th className="p-2 text-right">수량</th>
                      <th className="p-2 text-right">손익</th>
                      <th className="p-2 text-center">체결</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.trades.map((trade) => (
                      <tr key={trade.date} className="border-b">
                        <td className="p-2">{trade.date}</td>
                        <td className="p-2 text-right">{formatNumber(trade.open_price)}</td>
                        <td className="p-2 text-right">{formatNumber(trade.target_price)}</td>
                        <td className="p-2 text-right">
                          {trade.entry_price ? formatNumber(trade.entry_price) : '-'}
                        </td>
                        <td className="p-2 text-right">
                          {trade.exit_price ? formatNumber(trade.exit_price) : '-'}
                        </td>
                        <td className="p-2 text-right">{trade.buy_qty}</td>
                        <td className={`p-2 text-right font-medium ${trade.profit_loss >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                          {trade.is_executed ? (
                            <>
                              {trade.profit_loss >= 0 ? '+' : ''}
                              {formatCurrency(trade.profit_loss)}
                            </>
                          ) : '-'}
                        </td>
                        <td className="p-2 text-center">
                          {trade.is_executed ? (
                            <span className="text-green-600">O</span>
                          ) : (
                            <span className="text-muted-foreground">X</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}
      </DialogContent>
    </Dialog>
  );
}

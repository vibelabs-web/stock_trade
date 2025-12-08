'use client';

import { useState, useEffect } from 'react';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Button } from '@/components/ui/button';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { api, Config, StockInfo, StockConfigItem, AccountBalance } from '@/lib/api';
import { Search, X, Plus, ToggleLeft, ToggleRight, Wallet } from 'lucide-react';

interface SettingsModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  currentConfig: Config | null;
  onSave: (config: Config) => void;
  isBotRunning?: boolean;  // 매매 실행 중인지 여부
}

export function SettingsModal({
  open,
  onOpenChange,
  currentConfig,
  onSave,
  isBotRunning = false,
}: SettingsModalProps) {
  const [capital, setCapital] = useState(3000000);
  const [kValue, setKValue] = useState(0.5);
  const [testMode, setTestMode] = useState(false);
  const [loading, setLoading] = useState(false);

  // 익절 설정
  const [takeProfitType, setTakeProfitType] = useState<'range' | 'fixed'>('range');
  const [takeProfitMultiplier, setTakeProfitMultiplier] = useState(1.0);
  const [takeProfitPct, setTakeProfitPct] = useState(3.0);

  // 멀티 종목 리스트
  const [stocks, setStocks] = useState<StockConfigItem[]>([]);

  // 종목 검색 관련 상태
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<StockInfo[]>([]);
  const [searching, setSearching] = useState(false);

  // 계좌 잔고
  const [accountBalance, setAccountBalance] = useState<number | null>(null);
  const [loadingBalance, setLoadingBalance] = useState(false);

  // 모달 열릴 때 잔고 조회
  useEffect(() => {
    if (open) {
      fetchBalance();
    }
  }, [open]);

  const fetchBalance = async () => {
    try {
      setLoadingBalance(true);
      const data = await api.account.getBalance();
      setAccountBalance(data.balance);
    } catch (error) {
      console.error('잔고 조회 실패:', error);
      setAccountBalance(null);
    } finally {
      setLoadingBalance(false);
    }
  };

  const handleUseBalance = () => {
    if (accountBalance !== null && accountBalance > 0) {
      setCapital(accountBalance);
    }
  };

  useEffect(() => {
    if (currentConfig) {
      setCapital(currentConfig.trading.total_capital);
      setKValue(currentConfig.trading.k_value);
      setTestMode(currentConfig.trading.test_mode);
      setTakeProfitType(currentConfig.trading.take_profit_type || 'range');
      setTakeProfitMultiplier(currentConfig.trading.take_profit_multiplier || 1.0);
      setTakeProfitPct(currentConfig.trading.take_profit_pct || 3.0);

      // 멀티 종목 로드 (capital 필드 기본값 보장)
      if (currentConfig.stocks && currentConfig.stocks.length > 0) {
        setStocks(currentConfig.stocks.map(s => ({
          ...s,
          capital: s.capital ?? 0  // capital이 undefined면 0으로 설정
        })));
      } else if (currentConfig.stock) {
        // 하위 호환: 단일 종목을 배열로 변환
        setStocks([{
          symbol: currentConfig.stock.symbol,
          name: currentConfig.stock.name,
          market: currentConfig.stock.market,
          enabled: true,
          capital: 0
        }]);
      }
    }
  }, [currentConfig]);

  const handleSearch = async () => {
    if (!searchQuery || searchQuery.length < 1) return;

    try {
      setSearching(true);
      const results = await api.stocks.search(searchQuery);
      setSearchResults(results);
    } catch (error) {
      console.error('검색 실패:', error);
      alert('종목 검색에 실패했습니다.');
    } finally {
      setSearching(false);
    }
  };

  const handleAddStock = async (stock: StockInfo) => {
    // 중복 체크
    if (stocks.some(s => s.symbol === stock.code)) {
      alert('이미 추가된 종목입니다.');
      return;
    }

    // 최대 5개 제한
    if (stocks.length >= 5) {
      alert('최대 5개 종목까지 추가할 수 있습니다.');
      return;
    }

    const newStock: StockConfigItem = {
      symbol: stock.code,
      name: stock.name,
      market: stock.market,
      enabled: true,
      capital: 0  // 기본값: 균등 배분
    };

    // 매매 중이면 동적으로 봇 추가
    if (isBotRunning) {
      try {
        // 먼저 설정에 종목 추가
        await api.config.addStock(newStock);

        // 동적으로 봇 시작
        const result = await api.trading.addStockDynamic(stock.code, stock.name);
        console.log('동적 종목 추가:', result.message);

        if (result.capital_per_stock) {
          alert(`${stock.name} 추가 완료!\n종목당 자본금: ${result.capital_per_stock.toLocaleString()}원`);
        }
      } catch (error: any) {
        console.error('동적 종목 추가 실패:', error);
        const errorMsg = error.response?.data?.detail || error.message || '알 수 없는 오류';
        alert(`동적 종목 추가 실패: ${errorMsg}`);
        return;
      }
    }

    setStocks([...stocks, newStock]);
    setSearchResults([]);
    setSearchQuery('');
  };

  const handleRemoveStock = async (symbol: string) => {
    if (stocks.length <= 1) {
      alert('최소 1개 종목은 필요합니다.');
      return;
    }

    const stockToRemove = stocks.find(s => s.symbol === symbol);

    // 매매 중이면 해당 봇도 중지
    if (isBotRunning && stockToRemove) {
      try {
        await api.trading.removeStockDynamic(symbol);
        await api.config.removeStock(symbol);
        console.log(`${stockToRemove.name} 봇 중지 완료`);
      } catch (error: any) {
        console.error('동적 종목 제거 실패:', error);
        const errorMsg = error.response?.data?.detail || error.message || '알 수 없는 오류';
        alert(`종목 제거 실패: ${errorMsg}`);
        return;
      }
    }

    setStocks(stocks.filter(s => s.symbol !== symbol));
  };

  const handleToggleStock = (symbol: string) => {
    setStocks(stocks.map(s =>
      s.symbol === symbol ? { ...s, enabled: !s.enabled } : s
    ));
  };

  const getEnabledCount = () => stocks.filter(s => s.enabled).length;

  // 개별 설정된 금액 합계와 균등 배분 금액 계산
  const getCapitalInfo = () => {
    const enabledStocks = stocks.filter(s => s.enabled);
    const individualSum = enabledStocks.reduce((sum, s) => sum + (s.capital || 0), 0);
    const noCapitalCount = enabledStocks.filter(s => !s.capital || s.capital <= 0).length;
    const remaining = capital - individualSum;
    const equalShare = noCapitalCount > 0 && remaining > 0 ? Math.floor(remaining / noCapitalCount) : 0;
    return { individualSum, noCapitalCount, remaining, equalShare };
  };

  const getCapitalPerStock = () => {
    const enabledCount = getEnabledCount();
    return enabledCount > 0 ? Math.floor(capital / enabledCount) : 0;
  };

  // 종목별 투자금액 변경
  const handleStockCapitalChange = (symbol: string, newCapital: number) => {
    setStocks(stocks.map(s =>
      s.symbol === symbol ? { ...s, capital: newCapital } : s
    ));
  };

  const handleSave = async () => {
    if (stocks.length === 0) {
      alert('최소 1개 종목을 추가해주세요.');
      return;
    }

    if (getEnabledCount() === 0) {
      alert('최소 1개 종목을 활성화해주세요.');
      return;
    }

    try {
      setLoading(true);
      const updatedConfig = await api.config.update({
        stocks: stocks,
        trading: {
          total_capital: capital,
          k_value: kValue,
          test_mode: testMode,
          take_profit_type: takeProfitType,
          take_profit_multiplier: takeProfitMultiplier,
          take_profit_pct: takeProfitPct,
        },
      });

      onSave(updatedConfig);
      onOpenChange(false);
      alert('설정이 저장되었습니다!');
    } catch (error: any) {
      console.error('설정 저장 실패:', error);
      const errorMsg = error.response?.data?.detail || error.message || '알 수 없는 오류';
      alert(`설정 저장 실패: ${errorMsg}`);
    } finally {
      setLoading(false);
    }
  };

  const handleReset = async () => {
    if (!confirm('모든 설정을 초기화하시겠습니까?')) return;

    try {
      setLoading(true);
      const resetConfig = await api.config.reset();
      onSave(resetConfig);

      setCapital(resetConfig.trading.total_capital);
      setKValue(resetConfig.trading.k_value);
      setTestMode(resetConfig.trading.test_mode);
      setTakeProfitType(resetConfig.trading.take_profit_type || 'range');
      setTakeProfitMultiplier(resetConfig.trading.take_profit_multiplier || 1.0);
      setTakeProfitPct(resetConfig.trading.take_profit_pct || 3.0);

      if (resetConfig.stocks) {
        setStocks(resetConfig.stocks);
      }

      alert('설정이 초기화되었습니다.');
    } catch (error) {
      console.error('초기화 실패:', error);
      alert('설정 초기화에 실패했습니다.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[600px] max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>매매 설정</DialogTitle>
          <DialogDescription>
            멀티 종목 자동매매 설정을 관리합니다.
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-4 py-4">
          {/* 종목 관리 */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <Label className="text-sm font-semibold">종목 관리 ({stocks.length}/5)</Label>
              <span className="text-xs text-muted-foreground">
                활성 {getEnabledCount()}개 | 종목당 {getCapitalPerStock().toLocaleString()}원
              </span>
            </div>

            {/* 등록된 종목 리스트 */}
            {stocks.length > 0 && (
              <div className="space-y-2">
                {stocks.map((stock, index) => {
                  const capitalInfo = getCapitalInfo();
                  const displayCapital = stock.capital && stock.capital > 0
                    ? stock.capital
                    : capitalInfo.equalShare;

                  return (
                    <div
                      key={stock.symbol}
                      className={`p-3 rounded-lg border ${
                        stock.enabled ? 'bg-primary/5 border-primary/20' : 'bg-muted/50 opacity-60'
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-3">
                          <span className="text-xs text-muted-foreground w-4">{index + 1}</span>
                          <div>
                            <p className={`font-medium ${!stock.enabled ? 'line-through' : ''}`}>
                              {stock.name}
                            </p>
                            <p className="text-xs text-muted-foreground">
                              {stock.symbol} | {stock.market}
                            </p>
                          </div>
                        </div>
                        <div className="flex items-center gap-2">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleToggleStock(stock.symbol)}
                            className="h-8 w-8 p-0"
                          >
                            {stock.enabled ? (
                              <ToggleRight className="h-5 w-5 text-green-500" />
                            ) : (
                              <ToggleLeft className="h-5 w-5 text-gray-400" />
                            )}
                          </Button>
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => handleRemoveStock(stock.symbol)}
                            className="h-8 w-8 p-0 text-red-500 hover:text-red-600 hover:bg-red-50"
                          >
                            <X className="h-4 w-4" />
                          </Button>
                        </div>
                      </div>

                      {/* 종목별 투자금액 설정 */}
                      {stock.enabled && (
                        <div className="mt-2 pt-2 border-t border-dashed">
                          <div className="flex items-center gap-2">
                            <Label className="text-xs text-muted-foreground whitespace-nowrap">
                              투자금액:
                            </Label>
                            <Input
                              type="number"
                              value={stock.capital || ''}
                              onChange={(e) => handleStockCapitalChange(stock.symbol, Number(e.target.value))}
                              placeholder={`자동 (${capitalInfo.equalShare.toLocaleString()}원)`}
                              className="h-7 text-sm"
                              min={0}
                              step={100000}
                            />
                            <span className="text-xs text-muted-foreground whitespace-nowrap">
                              {stock.capital && stock.capital > 0
                                ? `${stock.capital.toLocaleString()}원`
                                : `자동: ${displayCapital.toLocaleString()}원`
                              }
                            </span>
                          </div>
                          <p className="text-xs text-muted-foreground mt-1">
                            0 또는 빈값 = 균등 배분
                          </p>
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            )}

            {/* 종목 추가 검색 */}
            {stocks.length < 5 && (
              <div className="space-y-2">
                <div className="flex gap-2">
                  <Input
                    placeholder="종목명 또는 코드로 검색 (예: 삼성전자)"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
                  />
                  <Button
                    onClick={handleSearch}
                    disabled={searching || !searchQuery}
                    size="icon"
                  >
                    {searching ? '...' : <Search className="h-4 w-4" />}
                  </Button>
                </div>

                {/* 검색 결과 */}
                {searchResults.length > 0 && (
                  <div className="border rounded-lg max-h-40 overflow-y-auto">
                    {searchResults.map((stock) => (
                      <div
                        key={stock.code}
                        className="flex items-center justify-between p-2 hover:bg-accent cursor-pointer border-b last:border-b-0"
                        onClick={() => handleAddStock(stock)}
                      >
                        <div>
                          <p className="font-medium text-sm">{stock.name}</p>
                          <p className="text-xs text-muted-foreground">
                            {stock.code} | {stock.market}
                          </p>
                        </div>
                        <Plus className="h-4 w-4 text-primary" />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="border-t my-2" />

          {/* 총 투자금 */}
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="capital" className="text-right">
              총 투자금
            </Label>
            <div className="col-span-3">
              <div className="flex gap-2">
                <Input
                  id="capital"
                  type="number"
                  value={capital}
                  onChange={(e) => setCapital(Number(e.target.value))}
                  min={100000}
                  step={100000}
                  className="flex-1"
                />
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={handleUseBalance}
                  disabled={loadingBalance || accountBalance === null || accountBalance <= 0}
                  className="whitespace-nowrap"
                >
                  <Wallet className="h-4 w-4 mr-1" />
                  {loadingBalance ? '...' : '예수금 사용'}
                </Button>
              </div>
              <p className="text-xs text-muted-foreground mt-1">
                {capital.toLocaleString()}원 (종목당 {getCapitalPerStock().toLocaleString()}원 배분)
                {accountBalance !== null && (
                  <span className="ml-2 text-yellow-600">
                    | 예수금: {accountBalance.toLocaleString()}원
                  </span>
                )}
              </p>
            </div>
          </div>

          {/* K값 */}
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="k-value" className="text-right">
              K값
            </Label>
            <div className="col-span-3">
              <Input
                id="k-value"
                type="number"
                value={kValue}
                onChange={(e) => setKValue(Number(e.target.value))}
                min={0.1}
                max={1.0}
                step={0.1}
              />
              <p className="text-xs text-muted-foreground mt-1">
                변동성 돌파 계수 (0.1 ~ 1.0)
              </p>
            </div>
          </div>

          {/* 테스트 모드 */}
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="test-mode" className="text-right">
              테스트 모드
            </Label>
            <div className="col-span-3 flex items-center space-x-2">
              <input
                id="test-mode"
                type="checkbox"
                checked={testMode}
                onChange={(e) => setTestMode(e.target.checked)}
                className="h-4 w-4"
              />
              <Label htmlFor="test-mode" className="font-normal">
                실제 주문 없이 시뮬레이션만 실행
              </Label>
            </div>
          </div>

          <div className="border-t my-2" />

          {/* 익절 설정 */}
          <div className="space-y-3">
            <Label className="text-sm font-semibold">익절 설정</Label>

            {/* 익절 방식 선택 */}
            <div className="grid grid-cols-4 items-center gap-4">
              <Label className="text-right">익절 방식</Label>
              <div className="col-span-3 flex gap-4">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="radio"
                    name="take-profit-type"
                    value="range"
                    checked={takeProfitType === 'range'}
                    onChange={() => setTakeProfitType('range')}
                    className="h-4 w-4"
                  />
                  <span className="text-sm">변동폭 비례</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="radio"
                    name="take-profit-type"
                    value="fixed"
                    checked={takeProfitType === 'fixed'}
                    onChange={() => setTakeProfitType('fixed')}
                    className="h-4 w-4"
                  />
                  <span className="text-sm">고정 %</span>
                </label>
              </div>
            </div>

            {/* 변동폭 비례 승수 (M) */}
            {takeProfitType === 'range' && (
              <div className="grid grid-cols-4 items-center gap-4">
                <Label htmlFor="tp-multiplier" className="text-right">
                  승수 (M)
                </Label>
                <div className="col-span-3">
                  <Input
                    id="tp-multiplier"
                    type="number"
                    value={takeProfitMultiplier}
                    onChange={(e) => setTakeProfitMultiplier(Number(e.target.value))}
                    min={0.5}
                    max={5.0}
                    step={0.5}
                  />
                  <p className="text-xs text-muted-foreground mt-1">
                    익절가 = 매수가 + (14분 변동폭 x {takeProfitMultiplier})
                  </p>
                </div>
              </div>
            )}

            {/* 고정 % 익절 */}
            {takeProfitType === 'fixed' && (
              <div className="grid grid-cols-4 items-center gap-4">
                <Label htmlFor="tp-pct" className="text-right">
                  목표 수익률
                </Label>
                <div className="col-span-3">
                  <Input
                    id="tp-pct"
                    type="number"
                    value={takeProfitPct}
                    onChange={(e) => setTakeProfitPct(Number(e.target.value))}
                    min={0.5}
                    max={20.0}
                    step={0.5}
                  />
                  <p className="text-xs text-muted-foreground mt-1">
                    익절가 = 매수가 x (1 + {takeProfitPct}%) = 매수가의 {(100 + takeProfitPct).toFixed(1)}%
                  </p>
                </div>
              </div>
            )}
          </div>
        </div>

        <DialogFooter>
          <Button
            variant="outline"
            onClick={handleReset}
            disabled={loading}
          >
            초기화
          </Button>
          <Button onClick={handleSave} disabled={loading}>
            {loading ? '저장 중...' : '저장'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

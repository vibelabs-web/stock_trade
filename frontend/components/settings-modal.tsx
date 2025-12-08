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
import { api, Config, StockInfo } from '@/lib/api';
import { Search } from 'lucide-react';

interface SettingsModalProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  currentConfig: Config | null;
  onSave: (config: Config) => void;
}

export function SettingsModal({
  open,
  onOpenChange,
  currentConfig,
  onSave,
}: SettingsModalProps) {
  const [capital, setCapital] = useState(3000000);
  const [kValue, setKValue] = useState(0.5);
  const [testMode, setTestMode] = useState(false);
  const [loading, setLoading] = useState(false);

  // 익절 설정
  const [takeProfitType, setTakeProfitType] = useState<'range' | 'fixed'>('range');
  const [takeProfitMultiplier, setTakeProfitMultiplier] = useState(1.0);
  const [takeProfitPct, setTakeProfitPct] = useState(3.0);

  // 종목 검색 관련 상태
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResults, setSearchResults] = useState<StockInfo[]>([]);
  const [searching, setSearching] = useState(false);
  const [selectedStock, setSelectedStock] = useState<StockInfo | null>(null);

  useEffect(() => {
    if (currentConfig) {
      setCapital(currentConfig.trading.total_capital);
      setKValue(currentConfig.trading.k_value);
      setTestMode(currentConfig.trading.test_mode);
      setTakeProfitType(currentConfig.trading.take_profit_type || 'range');
      setTakeProfitMultiplier(currentConfig.trading.take_profit_multiplier || 1.0);
      setTakeProfitPct(currentConfig.trading.take_profit_pct || 3.0);
      setSelectedStock({
        code: currentConfig.stock.symbol,
        name: currentConfig.stock.name,
        market: currentConfig.stock.market,
      });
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

  const handleSave = async () => {
    if (!selectedStock) {
      alert('종목을 선택해주세요.');
      return;
    }
    
    try {
      setLoading(true);
      const updatedConfig = await api.config.update({
        stock: {
          symbol: selectedStock.code,
          name: selectedStock.name,
          market: selectedStock.market,
        },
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
      alert('✅ 설정이 저장되었습니다!');
    } catch (error: any) {
      console.error('설정 저장 실패:', error);
      const errorMsg = error.response?.data?.detail || error.message || '알 수 없는 오류';
      alert(`❌ 설정 저장 실패: ${errorMsg}`);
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
      setSelectedStock({
        code: resetConfig.stock.symbol,
        name: resetConfig.stock.name,
        market: resetConfig.stock.market,
      });
      
      alert('✅ 설정이 초기화되었습니다.');
    } catch (error) {
      console.error('초기화 실패:', error);
      alert('❌ 설정 초기화에 실패했습니다.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[525px]">
        <DialogHeader>
          <DialogTitle>⚙️ 매매 설정</DialogTitle>
          <DialogDescription>
            총 투자금과 변동성 돌파 전략 설정을 관리합니다.
          </DialogDescription>
        </DialogHeader>

        <div className="grid gap-4 py-4">
          {/* 종목 검색 */}
          <div className="space-y-3">
            <Label className="text-sm font-semibold">🔍 종목 검색 및 선택</Label>
            
            {/* 현재 선택된 종목 */}
            {selectedStock && (
              <div className="rounded-lg border p-3 bg-primary/5">
                <p className="text-xs text-muted-foreground mb-1">현재 선택된 종목</p>
                <p className="text-lg font-semibold">{selectedStock.name}</p>
                <p className="text-sm text-muted-foreground">
                  {selectedStock.code} · {selectedStock.market}
                </p>
              </div>
            )}
            
            {/* 검색 입력 */}
            <div className="flex gap-2">
              <Input
                placeholder="종목명 또는 코드 입력 (예: 삼성전자, 005930)"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
              />
              <Button 
                onClick={handleSearch} 
                disabled={searching || !searchQuery}
                size="icon"
              >
                <Search className="h-4 w-4" />
              </Button>
            </div>
            
            {/* 검색 결과 */}
            {searchResults.length > 0 && (
              <div className="border rounded-lg max-h-48 overflow-y-auto">
                {searchResults.map((stock) => (
                  <div
                    key={stock.code}
                    className={`p-3 cursor-pointer hover:bg-accent transition-colors border-b last:border-b-0 ${
                      selectedStock?.code === stock.code ? 'bg-primary/10' : ''
                    }`}
                    onClick={() => {
                      setSelectedStock(stock);
                      setSearchResults([]);
                      setSearchQuery('');
                    }}
                  >
                    <div className="flex justify-between items-start">
                      <div>
                        <p className="font-semibold">{stock.name}</p>
                        <p className="text-xs text-muted-foreground">
                          {stock.code} · {stock.market}
                        </p>
                      </div>
                      {stock.prev_close && (
                        <p className="text-sm text-muted-foreground">
                          {new Intl.NumberFormat('ko-KR').format(stock.prev_close)}원
                        </p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
            
            {searching && (
              <p className="text-sm text-muted-foreground text-center py-2">
                검색 중...
              </p>
            )}
          </div>
          
          <div className="border-t my-2" />

          {/* 총 투자금 */}
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="capital" className="text-right">
              총 투자금
            </Label>
            <div className="col-span-3">
              <Input
                id="capital"
                type="number"
                value={capital}
                onChange={(e) => setCapital(Number(e.target.value))}
                className="col-span-3"
                min={100000}
                step={100000}
              />
              <p className="text-xs text-muted-foreground mt-1">
                {new Intl.NumberFormat('ko-KR').format(capital)}원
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
                className="col-span-3"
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
            <Label className="text-sm font-semibold">🎯 익절 설정</Label>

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
                    익절가 = 매수가 + (14분 변동폭 × {takeProfitMultiplier})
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
                    익절가 = 매수가 × (1 + {takeProfitPct}%) = 매수가의 {(100 + takeProfitPct).toFixed(1)}%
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
            🔄 초기화
          </Button>
          <Button onClick={handleSave} disabled={loading}>
            {loading ? '저장 중...' : '💾 저장'}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}


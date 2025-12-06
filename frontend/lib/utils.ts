import { type ClassValue, clsx } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatNumber(num: number): string {
  return new Intl.NumberFormat('ko-KR').format(num);
}

export function formatCurrency(num: number): string {
  return `${formatNumber(num)}원`;
}

export function formatDateTime(dateStr: string, timeStr: string): string {
  return `${dateStr} ${timeStr}`;
}


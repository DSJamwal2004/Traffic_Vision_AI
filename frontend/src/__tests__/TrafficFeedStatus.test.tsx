import { render, screen, act } from '@testing-library/react';
import { TrafficFeedStatus } from '../components/ui/TrafficFeedStatus';
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';

describe('TrafficFeedStatus', () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders neutral state when lastUpdated is null', () => {
    render(<TrafficFeedStatus lastUpdated={null} />);
    expect(screen.getByText(/Traffic Feed: Simulation/i)).toBeInTheDocument();
    expect(screen.getByText(/Waiting for data.../i)).toBeInTheDocument();
  });

  it('renders live state for fresh timestamps', () => {
    const now = Date.now();
    // Set system time to match now
    vi.setSystemTime(now);
    
    // Create a timestamp exactly 5 seconds ago
    const lastUpdated = new Date(now - 5000).toISOString();
    
    render(<TrafficFeedStatus lastUpdated={lastUpdated} />);
    
    expect(screen.getByText('Live Simulation')).toBeInTheDocument();
    expect(screen.getByText('Updated 5s ago')).toBeInTheDocument();
  });

  it('renders stale state when timestamp is older than 60s', () => {
    const now = Date.now();
    vi.setSystemTime(now);
    
    // Create a timestamp 65 seconds ago
    const lastUpdated = new Date(now - 65000).toISOString();
    
    render(<TrafficFeedStatus lastUpdated={lastUpdated} />);
    
    expect(screen.getByText('Traffic feed delayed')).toBeInTheDocument();
    expect(screen.getByText('Updated 65s ago')).toBeInTheDocument();
  });

  it('judges staleness against the real polling interval of a traffic API', () => {
    const now = Date.now();
    vi.setSystemTime(now);
    const feed = { enabled: true, source: 'tomtom', interval_seconds: 300 };

    // 4 minutes after a 5-minute poll is on schedule, not delayed.
    render(<TrafficFeedStatus lastUpdated={new Date(now - 240_000).toISOString()} feed={feed} />);
    expect(screen.getByText('Live traffic (TomTom)')).toBeInTheDocument();
    expect(screen.getByText('Updated 4m ago')).toBeInTheDocument();
  });

  it('flags a traffic API feed after more than two missed polls', () => {
    const now = Date.now();
    vi.setSystemTime(now);
    const feed = { enabled: true, source: 'tomtom', interval_seconds: 300 };

    render(<TrafficFeedStatus lastUpdated={new Date(now - 800_000).toISOString()} feed={feed} />);
    expect(screen.getByText('Traffic feed delayed')).toBeInTheDocument();
  });

  it('updates the seconds counter over time', () => {
    const now = Date.now();
    vi.setSystemTime(now);
    
    const lastUpdated = new Date(now - 5000).toISOString();
    render(<TrafficFeedStatus lastUpdated={lastUpdated} />);
    
    expect(screen.getByText('Updated 5s ago')).toBeInTheDocument();
    
    // Advance time by 3 seconds
    act(() => {
      vi.advanceTimersByTime(3000);
    });
    
    expect(screen.getByText('Updated 8s ago')).toBeInTheDocument();
  });
});

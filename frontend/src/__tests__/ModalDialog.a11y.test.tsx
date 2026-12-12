import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import { ConfirmDialog } from '../components/ui/ConfirmDialog';

describe('ConfirmDialog keyboard and screen-reader behaviour', () => {
  const base = { isOpen: true, title: 'Delete segment', message: 'This cannot be undone.', onConfirm: () => {} };

  it('is announced as a labelled alert dialog and focuses Cancel', () => {
    render(<ConfirmDialog {...base} onCancel={() => {}} />);
    const dialog = screen.getByRole('alertdialog', { name: 'Delete segment' });
    expect(dialog).toBeTruthy();
    expect(document.activeElement).toBe(screen.getByRole('button', { name: 'Cancel' }));
  });

  it('closes on Escape unless an action is in progress', () => {
    const onCancel = vi.fn();
    const { rerender } = render(<ConfirmDialog {...base} onCancel={onCancel} />);
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(onCancel).toHaveBeenCalledTimes(1);
    rerender(<ConfirmDialog {...base} onCancel={onCancel} isLoading />);
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(onCancel).toHaveBeenCalledTimes(1);
  });

  it('gives the loading confirm button an accessible name', () => {
    render(<ConfirmDialog {...base} onCancel={() => {}} isLoading />);
    expect(screen.getByRole('button', { name: 'Working…' })).toBeTruthy();
  });
});

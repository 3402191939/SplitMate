export interface ExpenseActionItem {
  id: number;
  groupId: number;
  description: string;
  amountCents: number;
  payerId: number;
}

export interface ActionContext {
  expense: ExpenseActionItem;
  // Change when the acting user changes. Group and expense IDs are keyed internally.
  contextKey: string;
  onCancel: () => void;
}

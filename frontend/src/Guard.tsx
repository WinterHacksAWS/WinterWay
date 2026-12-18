import { Component, type ReactNode } from "react";

interface Props { children: ReactNode; instead: ReactNode; resetOn?: unknown }

/** Shows `instead` if anything inside fails, and tries again when `resetOn` changes. */
export class Guard extends Component<Props, { failed: boolean }> {
  override state = { failed: false };
  static getDerivedStateFromError() { return { failed: true }; }
  override componentDidUpdate(before: Props) {
    if (this.state.failed && before.resetOn !== this.props.resetOn) this.setState({ failed: false });
  }
  override render() { return this.state.failed ? this.props.instead : this.props.children; }
}

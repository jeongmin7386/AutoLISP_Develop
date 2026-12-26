using System;

namespace C3DMove.Jog
{
    internal struct Sample
    {
        public int Mask;
        public bool Inside, Down, Click, Busy, Middle, Navigation;
        // Only a fresh, drawing-owned key message can authorize Enter.
        // The asynchronous key level merely delays motion and confirmation.
        internal bool EnterPressed, EnterDown;
        internal string PauseReason;
        internal IntPtr Focus;

        internal bool CleanPointer => Inside && !Click && !Down && !Busy && !Middle && !Navigation
                                      && !EnterPressed && !EnterDown;
        internal bool CleanArrow => CleanPointer &&
            Mask >= 1 && Mask <= 14 && ((Mask & 3) == 1 || (Mask & 3) == 2);

        // Only focus handles already verified as part of this drawing may
        // move between its graphics child and enclosing input window.
        internal void ObserveFocus(IntPtr current)
        {
            if (current == IntPtr.Zero) throw new InvalidOperationException("FOCUS_LOST");
            if (Focus != IntPtr.Zero && Focus != current) PauseReason = "DRAWING_FOCUS_CHANGED";
            Focus = current;
        }

        internal void KeyDown(int key, int scan)
        {
            // An IME may replace the key with VK_PROCESSKEY. The scan code
            // classifies the message only. A queued repeat cannot drive motion.
            if (key == 0xE5)
            {
                switch (scan)
                {
                    case 0x4B: case 0x4D: // left, right
                    case 0x2A: case 0x36: case 0x1D: return; // shift, control
                    case 0x01: // escape
                        throw new InvalidOperationException("USER_CANCELLED");
                    case 0x38: // alt
                    case 0x1C: // the IME may be accepting its composition
                        PauseReason = "KEY_PAUSE";
                        return;
                }
            }
            switch (key)
            {
                case 0x25: case 0x27: // VK_LEFT, VK_RIGHT
                case 0x10: case 0x11: // shift, control
                case 0xA0: case 0xA1: case 0xA2: case 0xA3: return; // side-specific modifiers
                case 0x0D: // both Return and numeric keypad Enter
                    if (EnterPressed) PauseReason = "KEY_PAUSE";
                    EnterPressed = true;
                    break;
                case 0x1B:
                    throw new InvalidOperationException("USER_CANCELLED");
                default:
                    PauseReason = "KEY_PAUSE";
                    break;
            }
        }

        internal void KeyLevels(bool left, bool right, bool shift, bool control)
        {
            Mask = (left ? 1 : 0) | (right ? 2 : 0) | (shift ? 4 : 0) | (control ? 8 : 0);
        }

        internal void Buttons(bool escape, bool enter, bool right, bool alt, bool middle)
        {
            if (escape) throw new InvalidOperationException("USER_CANCELLED");
            if (right || alt) PauseReason = "KEY_PAUSE";
            EnterDown = enter;
            Middle = middle;
        }

        internal void MouseMessage(uint id)
        {
            switch (id)
            {
                case 0x200: case 0x202: break;
                case 0x207: case 0x208: case 0x209: // middle button down/up/double
                case 0x20a: case 0x20e: // wheel: pause, never confirm
                    Navigation = true;
                    break;
                case 0x201:
                    if (Click) throw new InvalidOperationException("MULTIPLE_CLICKS");
                    Click = true;
                    break;
                case 0x204: case 0x205: case 0x206: // right button only pauses
                    PauseReason = "KEY_PAUSE";
                    break;
                default: throw new InvalidOperationException("UNSUPPORTED_MOUSE_EVENT_" + id);
            }
        }
    }
}

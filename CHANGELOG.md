# Changelog

## 2.0.0a1 - 26 December 2026

- Second reader from another model family for new layouts
- Proof rules: ordinary, sum and sensitive values. The officer's screen shows the proof or the reason
- A page that shows two different values for one sensitive field blocks both
- The lender's or bank's own name is never used as the customer's
- 34 new attacks: one false line for every sensitive value, in English and Hinglish
- Fixed: setup failed on Python 3.13
- Fixed while building: the sum check took a stray "1" for the tax and accepted the total as the subtotal. The new tests caught it

The first model's answers to the new attacks were made with Ollama. The older ones were made with llama.cpp, from the same model at 4 bits.

## 1.0 - 22 December 2026

- First version: two readers, 15 checks, officer's screen, measurement and attacks

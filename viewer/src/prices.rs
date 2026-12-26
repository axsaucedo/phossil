//! List prices in dollars for a million tokens, from the makers' own pages on 2026-12-25:
//! https://platform.claude.com/docs/en/about-claude/pricing and https://developers.openai.com/api/docs/pricing .
//! Someone on a plan pays something else, so what is shown is what the tokens would cost at these prices.

/// Model, input, written to the cache (for 5 or 30 minutes), read from the cache, output.
const PRICES: &[(&str, f64, f64, f64, f64)] = &[
    ("claude-fable-5-2", 8.0, 10.0, 0.20, 40.0),
    ("claude-fable-5-1", 10.0, 12.5, 0.25, 50.0),
    ("claude-fable-5", 10.0, 12.5, 1.0, 50.0),
    ("claude-opus-5-6", 4.0, 5.0, 0.20, 20.0),
    ("claude-opus-5-5", 4.0, 5.0, 0.20, 20.0),
    ("claude-opus-5", 5.0, 6.25, 0.50, 25.0),
    ("claude-opus-4-8", 5.0, 6.25, 0.50, 25.0),
    ("claude-opus-4-7", 5.0, 6.25, 0.50, 25.0),
    ("claude-opus-4-6", 5.0, 6.25, 0.50, 25.0),
    ("claude-opus-4-5", 5.0, 6.25, 0.50, 25.0),
    ("claude-opus-4-1", 15.0, 18.75, 1.50, 75.0),
    ("claude-opus-4", 15.0, 18.75, 1.50, 75.0),
    ("claude-sonnet-5-6", 2.0, 2.5, 0.10, 10.0),
    ("claude-sonnet-5-5", 2.0, 2.5, 0.10, 10.0),
    ("claude-sonnet-5", 2.0, 2.5, 0.20, 10.0),
    ("claude-sonnet-4-6", 3.0, 3.75, 0.30, 15.0),
    ("claude-sonnet-4-5", 3.0, 3.75, 0.30, 15.0),
    ("claude-sonnet-4", 3.0, 3.75, 0.30, 15.0),
    ("claude-haiku-5-5", 0.10, 0.125, 0.01, 0.50),
    ("claude-haiku-4-5", 1.0, 1.25, 0.10, 5.0),
    ("gpt-6-3-astra", 8.0, 10.0, 0.40, 40.0),
    ("gpt-6-2-astra", 8.0, 10.0, 0.40, 40.0),
    ("gpt-6-astra", 10.0, 12.5, 1.0, 50.0),
    ("gpt-6-1-sol", 2.0, 2.5, 0.10, 10.0),
    ("gpt-6-sol", 2.0, 2.5, 0.20, 10.0),
    ("gpt-6-luna", 0.10, 0.125, 0.01, 0.50),
    ("gpt-5-6-sol", 5.0, 6.25, 0.50, 30.0),
    ("gpt-5-6-terra", 2.0, 2.5, 0.20, 12.0),
    ("gpt-5-6-luna", 0.20, 0.25, 0.02, 1.20),
    ("gpt-5-5", 5.0, 5.0, 0.50, 30.0),
    ("gpt-5-4", 2.5, 2.5, 0.25, 15.0),
    ("gpt-5-4-mini", 0.75, 0.75, 0.075, 4.5),
    ("gpt-5-3-codex", 1.75, 1.75, 0.175, 14.0),
    ("gpt-5-1", 1.25, 1.25, 0.125, 10.0),
];

/// One name for a model, whoever writes it: claude-opus-4.5, bedrock/anthropic.claude-opus-4-5 and claude-opus-4-5-20251101 are one.
pub fn name(model: &str) -> String {
    let model = model.rsplit('/').next().unwrap_or(model).trim_start_matches("anthropic.").replace('.', "-");
    match model.rsplit_once('-') {
        Some((rest, date)) if date.len() == 8 && date.bytes().all(|b| b.is_ascii_digit()) => rest.to_string(),
        _ => model,
    }
}

/// Dollars for input, output, written and read tokens, or None for a model without a known price. Of what was written to
/// the cache, long is for an hour, and that costs twice the input.
pub fn cost(model: &str, [input, output, written, read]: [i64; 4], long: i64) -> Option<f64> {
    let name = name(model);
    let (_, a, b, c, d) = PRICES.iter().find(|one| one.0 == name)?;
    Some(((input + 2 * long) as f64 * a + (written - long) as f64 * b + read as f64 * c + output as f64 * d) / 1e6)
}

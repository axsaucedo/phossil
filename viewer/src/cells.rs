//! The terminal: lines made of coloured pieces, keys and mouse, and only the lines that changed are written.
use std::io::Write;
use std::sync::atomic::{AtomicBool, Ordering};
use unicode_width::UnicodeWidthChar;

pub type Colour = (u8, u8, u8);
/// ph lights exactly NEON in the pane in front. The rest are its stops, its states and its selection.
pub const NEON: Colour = (184, 44, 255);
pub const BLUE: Colour = (0, 176, 255);
pub const PINK: Colour = (254, 94, 136);
pub const PURPLE: Colour = (176, 135, 255);
pub const TEXT: Colour = (236, 230, 250);
pub const SOFT: Colour = (190, 178, 215);
pub const DIM: Colour = (132, 118, 162);
pub const FAINT: Colour = (62, 44, 92);
pub const PICK: Colour = (50, 34, 77);
pub const OWN: Colour = (30, 16, 46);
pub const AMBER: Colour = (255, 180, 84);
pub const GREEN: Colour = (60, 230, 176);
pub const RED: Colour = (255, 85, 120);
pub const WHITE: Colour = (255, 255, 255);

pub fn mix(a: Colour, b: Colour, t: f64) -> Colour {
    let one = |a: u8, b: u8| (a as f64 + (b as f64 - a as f64) * t.clamp(0.0, 1.0)) as u8;
    (one(a.0, b.0), one(a.1, b.1), one(a.2, b.2))
}

fn cells(c: char) -> usize {
    c.width().unwrap_or(0)
}

pub fn width(text: &str) -> usize {
    text.chars().map(cells).sum()
}

/// Text from a session as it may stand on the screen: no control codes, nothing that turns the direction or has no width.
/// Colours that a tool printed go too.
pub fn clean(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    let mut rest = text.chars().peekable();
    while let Some(c) = rest.next() {
        match c {
            '\x1b' => match rest.next() {
                Some('[') => while rest.next().is_some_and(|c| !('@'..='~').contains(&c)) {},
                Some(']' | 'P' | '_' | '^' | 'X') => {
                    while let Some(c) = rest.next() {
                        if c == '\x07' || c == '\x1b' && rest.next_if_eq(&'\\').is_some() {
                            break;
                        }
                    }
                }
                _ => {}
            },
            '\t' => out.push_str("    "),
            '\n' => out.push('\n'),
            c if c.is_control() || cells(c) == 0 => {}
            c => out.push(c),
        }
    }
    out
}

pub fn one_line(text: &str) -> String {
    clean(text).split_whitespace().collect::<Vec<_>>().join(" ")
}

/// Exactly so many cells: cut or filled.
pub fn fit(text: &str, room: usize) -> String {
    let whole = width(text);
    if whole <= room {
        return format!("{text}{}", " ".repeat(room - whole));
    }
    if room == 0 {
        return String::new();
    }
    let (mut out, mut used) = (String::new(), 0);
    for c in text.chars() {
        if used + cells(c) > room - 1 {
            break;
        }
        out.push(c);
        used += cells(c);
    }
    format!("{out}…{}", " ".repeat(room - 1 - used))
}

pub fn wrap(text: &str, room: usize) -> Vec<String> {
    let room = room.max(4);
    let mut out = Vec::new();
    for line in clean(text).split('\n') {
        let (mut now, mut used, mut space) = (String::new(), 0, None);
        for c in line.trim_end().chars() {
            if used + cells(c) > room {
                // At a space, if there is one in the second half.
                let rest = match space.filter(|&(_, at)| at > room / 2) {
                    Some((byte, _)) => now.split_off(byte),
                    None => String::new(),
                };
                out.push(now.trim_end().to_string());
                now = rest;
                used = width(&now);
                space = None;
            }
            now.push(c);
            used += cells(c);
            if c == ' ' {
                space = Some((now.len(), used));
            }
        }
        out.push(now);
    }
    out
}

#[derive(Clone)]
struct Piece {
    text: String,
    colour: Colour,
    ground: Option<Colour>,
    bold: bool,
}

/// One line of the screen.
#[derive(Clone, Default)]
pub struct Row {
    pieces: Vec<Piece>,
    pub width: usize,
    pub ground: Option<Colour>,
}

impl Row {
    pub fn on(ground: Option<Colour>) -> Row {
        Row { ground, ..Default::default() }
    }

    fn piece(mut self, text: String, colour: Colour, bold: bool) -> Row {
        self.width += width(&text);
        self.pieces.push(Piece { text, colour, ground: self.ground, bold });
        self
    }

    pub fn add(self, text: impl Into<String>, colour: Colour) -> Row {
        self.piece(text.into(), colour, false)
    }

    pub fn bold(self, text: impl Into<String>, colour: Colour) -> Row {
        self.piece(text.into(), colour, true)
    }

    pub fn fit(self, text: &str, colour: Colour, room: usize) -> Row {
        self.piece(fit(text, room), colour, false)
    }

    /// To the right by so many cells, for things in one column.
    pub fn right(self, text: &str, colour: Colour, room: usize) -> Row {
        let gap = room.saturating_sub(width(text));
        self.piece(format!("{}{}", " ".repeat(gap), fit(text, room - gap)), colour, false)
    }

    pub fn to(self, column: usize) -> Row {
        let gap = column.saturating_sub(self.width);
        self.piece(" ".repeat(gap), DIM, false)
    }

    pub fn join(mut self, other: &Row) -> Row {
        self.width += other.width;
        self.pieces.extend(other.pieces.iter().cloned());
        self
    }

    pub fn picked(mut self) -> Row {
        for piece in &mut self.pieces {
            piece.ground = Some(PICK);
        }
        self
    }

    /// Text in which what was searched is lit.
    pub fn lit(mut self, text: &str, words: &[String], colour: Colour, room: usize, bold: bool) -> Row {
        let text = fit(text, room);
        let marks = places(&text, words);
        let mut at = 0;
        for (from, to) in marks {
            if from > at {
                self = self.piece(text[at..from].to_string(), colour, bold);
            }
            if to > at {
                self = self.piece(text[from.max(at)..to].to_string(), NEON, true);
                at = to;
            }
        }
        self.piece(text[at..].to_string(), colour, bold)
    }

    pub fn is_lit(&self) -> bool {
        self.pieces.iter().any(|piece| piece.bold && piece.colour == NEON)
    }

    fn ansi(&self, room: usize) -> String {
        let (mut out, mut used) = (String::new(), 0);
        for piece in &self.pieces {
            if used >= room {
                break;
            }
            let text = if used + width(&piece.text) > room { fit(&piece.text, room - used) } else { piece.text.clone() };
            used += width(&text);
            let (r, g, b) = piece.colour;
            let ground = piece.ground.map_or("49".to_string(), |(r, g, b)| format!("48;2;{r};{g};{b}"));
            out += &format!("\x1b[{};38;2;{r};{g};{b};{ground}m{text}", if piece.bold { 1 } else { 22 });
        }
        out + "\x1b[0m\x1b[K"
    }
}

/// Stands before a word that counts only where a word begins, as in the full-text index.
pub const BEGIN: char = '\u{1}';

/// Where words stand in a text, whatever their case, in order.
pub fn places(text: &str, words: &[String]) -> Vec<(usize, usize)> {
    let mut found = Vec::new();
    for word in words.iter().filter(|word| !word.is_empty()) {
        let mut from = 0;
        while let Some((a, b)) = find(&text[from..], word) {
            found.push((from + a, from + b));
            from += b.max(a + 1);
        }
    }
    found.sort_unstable();
    found
}

/// Where to begin to show a text: where the words stand together, else at the first of them.
pub fn best(text: &str, words: &[String]) -> usize {
    find(text, &words.join(" ").replace(BEGIN, "")).or_else(|| places(text, words).first().copied()).map_or(0, |(at, _)| at)
}

/// The first place of a word in lower case, as bytes of the text itself. Lower case can have another length.
pub fn find(text: &str, word: &str) -> Option<(usize, usize)> {
    if let Some(word) = word.strip_prefix(BEGIN) {
        let mut from = 0;
        while let Some((a, b)) = find(&text[from..], word) {
            let (a, b) = (from + a, from + b);
            if !text[..a].chars().next_back().is_some_and(char::is_alphanumeric) || !word.starts_with(char::is_alphanumeric) || word.starts_with(crate::index::wide) {
                return Some((a, b));
            }
            from = a + text[a..].chars().next().map_or(1, char::len_utf8);
        }
        return None;
    }
    if text.is_ascii() && word.is_ascii() {
        let (text, word) = (text.as_bytes(), word.as_bytes());
        let first = [word.first()?.to_ascii_lowercase(), word.first()?.to_ascii_uppercase()];
        return (0..(text.len() + 1).checked_sub(word.len())?).find(|&at| (text[at] == first[0] || text[at] == first[1]) && text[at..at + word.len()].eq_ignore_ascii_case(word)).map(|at| (at, at + word.len()));
    }
    text.char_indices().find_map(|(at, _)| {
        let mut want = word.chars();
        let mut need = want.next();
        for (more, c) in text[at..].char_indices() {
            for low in c.to_lowercase() {
                if need != Some(low) {
                    return None;
                }
                need = want.next();
            }
            if need.is_none() {
                return Some((at, at + more + c.len_utf8()));
            }
        }
        None
    })
}

#[derive(Debug, Clone, PartialEq)]
pub enum Key {
    Char(char),
    Ctrl(char),
    Text(String),
    Enter,
    Esc,
    Tab,
    BackTab,
    Back,
    Up,
    Down,
    Left,
    Right,
    PageUp,
    PageDown,
    Home,
    End,
    Wheel(i64),
    Click(usize, usize),
    Help,
    Closed,
}

static RESIZED: AtomicBool = AtomicBool::new(false);
extern "C" fn resized(_: libc::c_int) {
    RESIZED.store(true, Ordering::Relaxed);
}
static ENDED: AtomicBool = AtomicBool::new(false);
extern "C" fn ended(_: libc::c_int) {
    ENDED.store(true, Ordering::Relaxed);
}

pub struct Terminal {
    before: libc::termios,
    shown: Vec<String>,
    size: (usize, usize),
    rest: Vec<u8>,
    wake: (i32, i32),
}

const LEAVE: &str = "\x1b[?2026l\x1b[?2004l\x1b[?1006l\x1b[?1000l\x1b[?25h\x1b[0m\x1b[?1049l";

impl Terminal {
    pub fn open() -> std::io::Result<Terminal> {
        unsafe {
            let mut before: libc::termios = std::mem::zeroed();
            if libc::tcgetattr(0, &mut before) != 0 || libc::isatty(1) == 0 {
                return Err(std::io::Error::other("this needs a terminal"));
            }
            let mut raw = before;
            libc::cfmakeraw(&mut raw);
            libc::tcsetattr(0, libc::TCSAFLUSH, &raw);
            libc::signal(libc::SIGWINCH, resized as *const () as libc::sighandler_t);
            for sign in [libc::SIGTERM, libc::SIGHUP, libc::SIGINT, libc::SIGQUIT] {
                libc::signal(sign, ended as *const () as libc::sighandler_t);
            }
            let mut wake = [0; 2];
            libc::pipe(wake.as_mut_ptr());
            for end in wake {
                libc::fcntl(end, libc::F_SETFL, libc::O_NONBLOCK);
                libc::fcntl(end, libc::F_SETFD, libc::FD_CLOEXEC);
            }
            put("\x1b[?1049h\x1b[?25l\x1b[?1000h\x1b[?1006h\x1b[?2004h\x1b[2J");
            // A crash must not leave the pane without echo and without a cursor.
            let old = std::panic::take_hook();
            std::panic::set_hook(Box::new(move |about| {
                if std::thread::current().name() == Some("main") {
                    put(LEAVE);
                    libc::tcsetattr(0, libc::TCSANOW, &before);
                    old(about);
                }
            }));
            Ok(Terminal { before, shown: Vec::new(), size: (0, 0), rest: Vec::new(), wake: (wake[0], wake[1]) })
        }
    }

    /// Something that other threads call to end the waiting for a key.
    pub fn waker(&self) -> impl Fn() + Send + Clone + 'static {
        let end = self.wake.1;
        move || unsafe {
            libc::write(end, b"!".as_ptr().cast(), 1);
        }
    }

    pub fn size(&self) -> (usize, usize) {
        let mut size: libc::winsize = unsafe { std::mem::zeroed() };
        unsafe { libc::ioctl(1, libc::TIOCGWINSZ, &mut size) };
        if size.ws_col == 0 { (80, 24) } else { (size.ws_col as usize, size.ws_row as usize) }
    }

    pub fn draw(&mut self, rows: &[Row]) {
        let (w, h) = self.size();
        let mut out = String::new();
        if self.size != (w, h) {
            self.size = (w, h);
            self.shown.clear();
            out += "\x1b[0m\x1b[2J";
        }
        for (y, row) in rows.iter().take(h).enumerate() {
            let line = row.ansi(w);
            if self.shown.get(y) != Some(&line) {
                out += &format!("\x1b[{}H{line}", y + 1);
                if self.shown.len() <= y {
                    self.shown.resize(y + 1, String::new());
                }
                self.shown[y] = line;
            }
        }
        if !out.is_empty() {
            put(&format!("\x1b[?2026h{out}\x1b[?2026l"));
        }
    }

    /// The keys since the last time. Waits for one, for a wake, or for so many milliseconds.
    pub fn keys(&mut self, wait: i32) -> Vec<Key> {
        let mut polls = [libc::pollfd { fd: 0, events: libc::POLLIN, revents: 0 }, libc::pollfd { fd: self.wake.0, events: libc::POLLIN, revents: 0 }];
        // The rest of a key comes at once or not at all. A paste can pause on the way.
        let wait = if self.rest.is_empty() { wait } else if self.rest.starts_with(PASTE) { 2_000 } else { 25 };
        let quiet = unsafe { libc::poll(polls.as_mut_ptr(), 2, wait) } == 0;
        if ENDED.load(Ordering::Relaxed) {
            return vec![Key::Closed];
        }
        let mut buffer = [0u8; 65536];
        if polls[1].revents != 0 {
            while unsafe { libc::read(self.wake.0, buffer.as_mut_ptr().cast(), buffer.len()) } > 0 {}
        }
        if polls[0].revents != 0 {
            let n = unsafe { libc::read(0, buffer.as_mut_ptr().cast(), buffer.len()) };
            if n <= 0 {
                return if n < 0 && std::io::Error::last_os_error().kind() == std::io::ErrorKind::Interrupted { vec![] } else { vec![Key::Closed] };
            }
            self.rest.extend_from_slice(&buffer[..n as usize]);
        }
        let (keys, used) = keys_in(&self.rest, quiet);
        self.rest.drain(..used);
        keys
    }
}

impl Drop for Terminal {
    fn drop(&mut self) {
        put(LEAVE);
        unsafe { libc::tcsetattr(0, libc::TCSAFLUSH, &self.before) };
    }
}

fn put(text: &str) {
    let mut out = std::io::stdout().lock();
    let _ = out.write_all(text.as_bytes());
    let _ = out.flush();
}

/// The keys in these bytes, and how many bytes they took. What has only begun stays, unless nothing more came (quiet).
const PASTE: &[u8] = b"\x1b[200~";

fn keys_in(bytes: &[u8], quiet: bool) -> (Vec<Key>, usize) {
    let (mut keys, mut at) = (Vec::new(), 0);
    while at < bytes.len() {
        let rest = &bytes[at..];
        let (key, used) = match rest[0] {
            0x1b if rest.len() == 1 && !quiet => break,
            0x1b if rest.starts_with(PASTE) => match rest.windows(6).position(|end| end == b"\x1b[201~") {
                Some(end) => (Some(Key::Text(String::from_utf8_lossy(&rest[6..end]).into_owned())), end + 6),
                None if quiet => (Some(Key::Text(String::from_utf8_lossy(&rest[6..]).into_owned())), rest.len()),
                None => break,
            },
            0x1b if rest.len() > 1 && (rest[1] == b'[' || rest[1] == b'O') => match rest[2..].iter().position(|b| (0x40..=0x7e).contains(b)) {
                Some(end) => (escape(&rest[2..2 + end], rest[2 + end]), end + 3),
                None if quiet => (None, rest.len()),
                None => break,
            },
            // Option with a key. It means nothing here, and must not count as escape and that key.
            0x1b if rest.len() > 1 && rest[1] != 0x1b => (None, 1 + rest[1..].iter().skip(1).take_while(|b| **b & 0xc0 == 0x80).count() + 1),
            0x1b => (Some(Key::Esc), 1),
            b'\r' | b'\n' => (Some(Key::Enter), 1),
            b'\t' => (Some(Key::Tab), 1),
            0x7f => (Some(Key::Back), 1),
            low @ 1..=0x1a => (Some(Key::Ctrl((low + 0x60) as char)), 1),
            low if low < 0x20 => (None, 1),
            first => {
                let long = match first { 0..=0x7f => 1, 0xc0..=0xdf => 2, 0xe0..=0xef => 3, 0xf0..=0xf7 => 4, _ => 1 };
                if rest.len() < long && !quiet {
                    break;
                }
                let long = long.min(rest.len());
                (std::str::from_utf8(&rest[..long]).ok().and_then(|text| text.chars().next()).map(Key::Char), long)
            }
        };
        keys.extend(key);
        at += used;
    }
    (keys, at)
}

fn escape(numbers: &[u8], end: u8) -> Option<Key> {
    let text = std::str::from_utf8(numbers).ok()?;
    if let Some(mouse) = text.strip_prefix('<') {
        let mut parts = mouse.split(';').filter_map(|n| n.parse::<usize>().ok());
        let (button, x, y) = (parts.next()?, parts.next()?, parts.next()?);
        return match button {
            64 => Some(Key::Wheel(-3)),
            65 => Some(Key::Wheel(3)),
            0 if end == b'M' => Some(Key::Click(x.saturating_sub(1), y.saturating_sub(1))),
            _ => None,
        };
    }
    Some(match (end, text) {
        (b'A', _) => Key::Up,
        (b'B', _) => Key::Down,
        (b'C', _) => Key::Right,
        (b'D', _) => Key::Left,
        (b'H', _) | (b'~', "1" | "7") => Key::Home,
        (b'F', _) | (b'~', "4" | "8") => Key::End,
        (b'~', "5") => Key::PageUp,
        (b'~', "6") => Key::PageDown,
        (b'Z', _) => Key::BackTab,
        (b'P', _) | (b'~', "11") => Key::Help,
        _ => return None,
    })
}

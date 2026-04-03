#include <Wire.h>
#include <LiquidCrystal_I2C.h>

LiquidCrystal_I2C lcd(0x27, 16, 2);

// ---- Pins ----
#define BUZZER_PIN   8
#define LED_PWM_PIN  9
#define JOY_BTN_PIN  2
#define Autostartpin 1
#define PIN_READWRITE 10
#define PIN_CONTRAST  12

// ---- Sprites / Terrain ----
#define SPRITE_TERRAIN_EMPTY ' '
#define SPRITE_TERRAIN_SOLID 5
#define SPRITE_TERRAIN_SOLID_RIGHT 6
#define SPRITE_TERRAIN_SOLID_LEFT 7

#define SPRITE_RUN1 1
#define SPRITE_RUN2 2
#define SPRITE_JUMP 3
#define SPRITE_JUMP_UPPER '.'
#define SPRITE_JUMP_LOWER 4

#define BOY_HORIZONTAL_POSITION 1
#define TERRAIN_WIDTH 16
#define TERRAIN_EMPTY 0
#define TERRAIN_LOWER_BLOCK 1
#define TERRAIN_UPPER_BLOCK 2

#define BOY_POSITION_OFF 0
#define BOY_POSITION_RUN_LOWER_1 1
#define BOY_POSITION_RUN_LOWER_2 2
#define BOY_POSITION_JUMP_1 3
#define BOY_POSITION_JUMP_2 4
#define BOY_POSITION_JUMP_3 5
#define BOY_POSITION_JUMP_4 6
#define BOY_POSITION_JUMP_5 7
#define BOY_POSITION_JUMP_6 8
#define BOY_POSITION_JUMP_7 9
#define BOY_POSITION_JUMP_8 10
#define BOY_POSITION_RUN_UPPER_1 11
#define BOY_POSITION_RUN_UPPER_2 12

// ---- Serial commands ----
#define CMD_JUMP  'J'
#define CMD_START 'S'
#define CMD_RESET 'R'

// ---- Notes ----
#define NOTE_C4  262
#define NOTE_D4  294
#define NOTE_E4  330
#define NOTE_F4  349
#define NOTE_G4  392
#define NOTE_A4  440
#define NOTE_B4  494
#define NOTE_C5  523
#define NOTE_D5  587
#define NOTE_E5  659
#define NOTE_F5  698
#define NOTE_G5  784

// ---- Game state buffers ----
static char terrainUpper[TERRAIN_WIDTH + 1];
static char terrainLower[TERRAIN_WIDTH + 1];
static bool jumpCommand = false;
static bool startCommand = false;

// ---- Scores & UI state ----
unsigned int bestScore = 0;
unsigned int lastScore = 0;
bool showGameOverMessage = false;

// ---- Idle prompt phase timing ----
bool promptShowHand = true;                 // true: "Show Hand Start", false: "Press Btn Start"
unsigned long promptPhaseStart = 0;         // when current phase began
const unsigned long PROMPT_PHASE_MS = 1200; // duration of each prompt

// ---- Joystick debounce (active LOW) ----
bool joyBtnState = HIGH, joyBtnLast = HIGH;
unsigned long joyBtnChangeTime = 0;
const unsigned long JOY_DEBOUNCE_MS = 25;

// ---- Non-blocking sound engine ----
unsigned long soundTimer = 0;
int currentSoundStep = 0;
int currentSoundType = 0; // 0=none, 1=jump, 2=start, 3=gameover, 4=collision

struct SoundNote {
  int frequency;
  int duration;
};

// Jump sound - quick upward chirp
SoundNote jumpSound[] = {{NOTE_C5, 100}, {NOTE_E5, 100}, {NOTE_G5, 150}};
int jumpSoundLength = 3;

// Start sound - happy melody
SoundNote startSound[] = {{NOTE_C4, 200}, {NOTE_E4, 200}, {NOTE_G4, 200}, {NOTE_C5, 400}};
int startSoundLength = 4;

// Game over sound - sad descending
SoundNote gameOverSound[] = {
  {NOTE_C5, 150}, {NOTE_B4, 150}, {NOTE_A4, 150}, {NOTE_G4, 150},
  {NOTE_F4, 150}, {NOTE_E4, 150}, {NOTE_D4, 150}, {NOTE_C4, 300}
};
int gameOverSoundLength = 8;

// Collision sound - warning crash
SoundNote collisionSound[] = {{150, 200}, {100, 200}};
int collisionSoundLength = 2;

// ---- Helpers ----
byte brightnessForFreq(int hz) {
  if (hz < 100) hz = 100;
  if (hz > 1000) hz = 1000;
  long brightness = 40 + (long)(hz - 100) * (255 - 40) / (1000 - 100);
  return (byte)brightness;
}

void startJumpSound()     { currentSoundType = 1; currentSoundStep = 0; soundTimer = millis(); }
void startStartSound()    { currentSoundType = 2; currentSoundStep = 0; soundTimer = millis(); }
void startGameOverSound() { currentSoundType = 3; currentSoundStep = 0; soundTimer = millis(); }
void startCollisionSound(){ currentSoundType = 4; currentSoundStep = 0; soundTimer = millis(); }

void processSoundEffects() {
  if (currentSoundType == 0) {
    noTone(BUZZER_PIN);
    analogWrite(LED_PWM_PIN, 0); // PWM LED off when silent
    return;
  }

  SoundNote* currentSound;
  int soundLength;

  switch (currentSoundType) {
    case 1: currentSound = jumpSound; soundLength = jumpSoundLength; break;
    case 2: currentSound = startSound; soundLength = startSoundLength; break;
    case 3: currentSound = gameOverSound; soundLength = gameOverSoundLength; break;
    case 4: currentSound = collisionSound; soundLength = collisionSoundLength; break;
    default: return;
  }

  if (millis() - soundTimer >= (unsigned long)currentSound[currentSoundStep].duration) {
    currentSoundStep++;
    if (currentSoundStep >= soundLength) {
      noTone(BUZZER_PIN);
      analogWrite(LED_PWM_PIN, 0);
      currentSoundType = 0;
      currentSoundStep = 0;
      return;
    } else {
      tone(BUZZER_PIN, currentSound[currentSoundStep].frequency);
      analogWrite(LED_PWM_PIN, brightnessForFreq(currentSound[currentSoundStep].frequency));
      soundTimer = millis();
    }
  }

  // Start first note if just beginning
  if (currentSoundStep == 0 && millis() - soundTimer == 0) {
    tone(BUZZER_PIN, currentSound[0].frequency);
    analogWrite(LED_PWM_PIN, brightnessForFreq(currentSound[0].frequency));
  }
}

// Debounced joystick press (returns true once per press)
bool joystickButtonPressed() {
  bool raw = digitalRead(JOY_BTN_PIN);          // HIGH=released (pull-up), LOW=pressed
  if (raw != joyBtnLast) {                      // edge seen -> start debounce timing
    joyBtnChangeTime = millis();
    joyBtnLast = raw;
  }
  if (millis() - joyBtnChangeTime > JOY_DEBOUNCE_MS && raw != joyBtnState) {
    joyBtnState = raw;                          // state stabilized
    if (joyBtnState == LOW) return true;        // falling edge = press
  }
  return false;
}

void initializeGraphics(){
  static byte graphics[] = {
    // Run position 1
    B01100, B01100, B00000, B01110, B11100, B01100, B11010, B10011,
    // Run position 2
    B01100, B01100, B00000, B01100, B01100, B01100, B01100, B01110,
    // Jump
    B01100, B01100, B00000, B11110, B01101, B11111, B10000, B00000,
    // Jump lower
    B11110, B01101, B11111, B10000, B00000, B00000, B00000, B00000,
    // Ground
    B11111, B11111, B11111, B11111, B11111, B11111, B11111, B11111,
    // Ground right
    B00011, B00011, B00011, B00011, B00011, B00011, B00011, B00011,
    // Ground left
    B11000, B11000, B11000, B11000, B11000, B11000, B11000, B11000,
  };

  for (int i = 0; i < 7; ++i) {
    lcd.createChar(i + 1, &graphics[i * 8]);
    delay(10);
  }

  for (int i = 0; i < TERRAIN_WIDTH; ++i) {
    terrainUpper[i] = SPRITE_TERRAIN_EMPTY;
    terrainLower[i] = SPRITE_TERRAIN_EMPTY;
  }

  lcd.clear();
}

void advanceTerrain(char* terrain, byte newTerrain){
  for (int i = 0; i < TERRAIN_WIDTH; ++i) {
    char current = terrain[i];
    char next = (i == TERRAIN_WIDTH-1) ? newTerrain : terrain[i+1];
    switch (current){
      case SPRITE_TERRAIN_EMPTY:
        terrain[i] = (next == SPRITE_TERRAIN_SOLID) ? SPRITE_TERRAIN_SOLID_RIGHT : SPRITE_TERRAIN_EMPTY;
        break;
      case SPRITE_TERRAIN_SOLID:
        terrain[i] = (next == SPRITE_TERRAIN_EMPTY) ? SPRITE_TERRAIN_SOLID_LEFT : SPRITE_TERRAIN_SOLID;
        break;
      case SPRITE_TERRAIN_SOLID_RIGHT:
        terrain[i] = SPRITE_TERRAIN_SOLID;
        break;
      case SPRITE_TERRAIN_SOLID_LEFT:
        terrain[i] = SPRITE_TERRAIN_EMPTY;
        break;
    }
  }
}

bool drawBoy(byte position, char* terrainUpper, char* terrainLower, unsigned int score) {
  bool collide = false;
  char upperSave = terrainUpper[BOY_HORIZONTAL_POSITION];
  char lowerSave = terrainLower[BOY_HORIZONTAL_POSITION];
  byte upper, lower;

  switch (position) {
    case BOY_POSITION_OFF: upper = lower = SPRITE_TERRAIN_EMPTY; break;
    case BOY_POSITION_RUN_LOWER_1: upper = SPRITE_TERRAIN_EMPTY; lower = SPRITE_RUN1; break;
    case BOY_POSITION_RUN_LOWER_2: upper = SPRITE_TERRAIN_EMPTY; lower = SPRITE_RUN2; break;
    case BOY_POSITION_JUMP_1:
    case BOY_POSITION_JUMP_8: upper = SPRITE_TERRAIN_EMPTY; lower = SPRITE_JUMP; break;
    case BOY_POSITION_JUMP_2:
    case BOY_POSITION_JUMP_7: upper = SPRITE_JUMP_UPPER; lower = SPRITE_JUMP_LOWER; break;
    case BOY_POSITION_JUMP_3:
    case BOY_POSITION_JUMP_4:
    case BOY_POSITION_JUMP_5:
    case BOY_POSITION_JUMP_6: upper = SPRITE_JUMP; lower = SPRITE_TERRAIN_EMPTY; break;
    case BOY_POSITION_RUN_UPPER_1: upper = SPRITE_RUN1; lower = SPRITE_TERRAIN_EMPTY; break;
    case BOY_POSITION_RUN_UPPER_2: upper = SPRITE_RUN2; lower = SPRITE_TERRAIN_EMPTY; break;
  }

  if (upper != ' ') {
    terrainUpper[BOY_HORIZONTAL_POSITION] = upper;
    collide = (upperSave != SPRITE_TERRAIN_EMPTY);
  }
  if (lower != ' ') {
    terrainLower[BOY_HORIZONTAL_POSITION] = lower;
    collide |= (lowerSave != SPRITE_TERRAIN_EMPTY);
  }

  terrainUpper[TERRAIN_WIDTH] = '\0';
  terrainLower[TERRAIN_WIDTH] = '\0';

  byte digits =
      (score > 9999) ? 5 :
      (score > 999) ? 4 :
      (score > 99) ? 3 :
      (score > 9) ? 2 : 1;

  char temp = terrainUpper[16 - digits];
  terrainUpper[16 - digits] = '\0';
  lcd.setCursor(0,0);
  lcd.print(terrainUpper);
  terrainUpper[16 - digits] = temp;
  lcd.setCursor(0,1);
  lcd.print(terrainLower);
  lcd.setCursor(16 - digits,0);
  lcd.print(score);

  terrainUpper[BOY_HORIZONTAL_POSITION] = upperSave;
  terrainLower[BOY_HORIZONTAL_POSITION] = lowerSave;
  return collide;
}

void setup(){
  pinMode(PIN_READWRITE, OUTPUT);
  digitalWrite(PIN_READWRITE, LOW);
  pinMode(PIN_CONTRAST, OUTPUT);
  digitalWrite(PIN_CONTRAST, LOW);

  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(LED_PWM_PIN, OUTPUT);
  analogWrite(LED_PWM_PIN, 0);

  pinMode(JOY_BTN_PIN, INPUT_PULLUP); // joystick button (active LOW)

  pinMode(Autostartpin, OUTPUT);
  digitalWrite(Autostartpin, HIGH);

  Serial.begin(9600);
  Serial.println("Arduino Gesture Game Ready");

  lcd.begin(16, 2);
  lcd.init();
  lcd.backlight();
  lcd.clear();

  initializeGraphics();

  startStartSound(); // welcome sound

  // Initialize idle prompt timer
  promptPhaseStart = millis();
}

void loop(){
  static byte boyPos = BOY_POSITION_RUN_LOWER_1;
  static byte newTerrainType = TERRAIN_EMPTY;
  static byte newTerrainDuration = 1;
  static bool playing = false;
  static unsigned int distance = 0;

  processSoundEffects();

  // ---- Serial commands ----
  if (Serial.available() > 0) {
    char command = Serial.read();
    switch(command) {
      case CMD_JUMP:
        jumpCommand = true;
        startJumpSound();
        Serial.println("ACK_JUMP");
        break;
      case CMD_START:
        startCommand = true;
        startStartSound();
        Serial.println("ACK_START");
        break;
      case CMD_RESET:
        playing = false;
        distance = 0;
        startGameOverSound();
        Serial.println("ACK_RESET");
        showGameOverMessage = false; // reset pending message
        break;
    }
  }

  // ---- Joystick button as alternate control ----
  if (joystickButtonPressed()) {
    if (playing) {
      if (boyPos <= BOY_POSITION_RUN_LOWER_2) jumpCommand = true;
      startJumpSound();
      Serial.println("BTN_JUMP");
    } else {
      startCommand = true;
      startStartSound();
      Serial.println("BTN_START");
    }
  }

  // ---------- IDLE / START SCREEN ----------
  if (!playing) {
    // Show Game Over message once
    if (showGameOverMessage) {
      lcd.clear();
      lcd.setCursor(0, 0); lcd.print("GAME OVER");
      lcd.setCursor(0, 1);
      lcd.print("S:"); lcd.print(lastScore);
      lcd.print(" B:"); lcd.print(bestScore);
      delay(1500);                // brief pause to read
      showGameOverMessage = false;
      promptPhaseStart = millis(); // re-seed prompt timer
    }

    // Static header with Best score
    static bool headerDrawn = false;
    static unsigned int lastShownBest = 0;

    if (!headerDrawn) {
      lcd.clear();
      lcd.setCursor(0, 0);
      lcd.print("Best: "); lcd.print(bestScore);
      headerDrawn = true;
      lastShownBest = bestScore;
    }

    // If best score changed while idle, refresh header
    if (lastShownBest != bestScore) {
      lcd.setCursor(0, 0);
      lcd.print("Best: "); lcd.print(bestScore);
      // optional: pad remaining chars if digits shrank
      int digits = (bestScore > 9999) ? 5 : (bestScore > 999) ? 4 : (bestScore > 99) ? 3 : (bestScore > 9) ? 2 : 1;
      for (int i = 0; i < 10 - digits; ++i) lcd.print(' ');
      lastShownBest = bestScore;
    }

    // Alternate prompts with phase timing on second line
    if (millis() - promptPhaseStart >= PROMPT_PHASE_MS) {
      promptShowHand = !promptShowHand;
      promptPhaseStart = millis();
      lcd.setCursor(0, 1);
      lcd.print("                "); // clear line
      lcd.setCursor(0, 1);
      lcd.print(promptShowHand ? "Show Hand Start" : "Press Btn Start");
    }

    // If start requested, begin game
    if (startCommand) {
      initializeGraphics();
      boyPos = BOY_POSITION_RUN_LOWER_1;
      playing = true;
      startCommand = false;
      distance = 0;
      Serial.println("GAME_STARTED");
      lcd.clear();
      headerDrawn = false; // so idle header redraws next time
    }
    return;
  }

  // ---------- GAME RUNNING ----------
  advanceTerrain(terrainLower, newTerrainType == TERRAIN_LOWER_BLOCK ? SPRITE_TERRAIN_SOLID : SPRITE_TERRAIN_EMPTY);
  advanceTerrain(terrainUpper, newTerrainType == TERRAIN_UPPER_BLOCK ? SPRITE_TERRAIN_SOLID : SPRITE_TERRAIN_EMPTY);

  if (--newTerrainDuration == 0) {
    if (newTerrainType == TERRAIN_EMPTY) {
      newTerrainType = (random(3) == 0) ? TERRAIN_UPPER_BLOCK : TERRAIN_LOWER_BLOCK;
      newTerrainDuration = 2 + random(10);
    } else {
      newTerrainType = TERRAIN_EMPTY;
      newTerrainDuration = 10 + random(10);
    }
  }

  if (jumpCommand) {
    if (boyPos <= BOY_POSITION_RUN_LOWER_2) boyPos = BOY_POSITION_JUMP_1;
    jumpCommand = false;
  }

  if (drawBoy(boyPos, terrainUpper, terrainLower, distance >> 3)) {
    lastScore = distance >> 3;
    if (lastScore > bestScore) bestScore = lastScore;

    startCollisionSound();
    playing = false;
    showGameOverMessage = true;

    Serial.println("GAME_OVER:" + String(lastScore));
  } else {
    if (boyPos == BOY_POSITION_RUN_LOWER_2 || boyPos == BOY_POSITION_JUMP_8) {
      boyPos = BOY_POSITION_RUN_LOWER_1;
    } else if ((boyPos >= BOY_POSITION_JUMP_3 && boyPos <= BOY_POSITION_JUMP_5) &&
               terrainLower[BOY_HORIZONTAL_POSITION] != SPRITE_TERRAIN_EMPTY) {
      boyPos = BOY_POSITION_RUN_UPPER_1;
    } else if (boyPos >= BOY_POSITION_RUN_UPPER_1 &&
               terrainLower[BOY_HORIZONTAL_POSITION] == SPRITE_TERRAIN_EMPTY) {
      boyPos = BOY_POSITION_JUMP_5;
    } else if (boyPos == BOY_POSITION_RUN_UPPER_2) {
      boyPos = BOY_POSITION_RUN_UPPER_1;
    } else {
      ++boyPos;
    }

    ++distance;

    digitalWrite(Autostartpin,
                 (terrainLower[BOY_HORIZONTAL_POSITION + 2] == SPRITE_TERRAIN_EMPTY)
                   ? HIGH : LOW);
  }

  delay(100);  // Game runs at ~10 FPS
}
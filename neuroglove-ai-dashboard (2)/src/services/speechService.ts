/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

class SpeechService {
  private enabled: boolean = false;
  private lastSpoken: string = '';
  private rate: number = 1.0;

  setEnabled(enabled: boolean) {
    this.enabled = enabled;
  }

  setRate(rate: number) {
    this.rate = rate;
  }

  speak(text: string) {
    if (!this.enabled || !window.speechSynthesis) return;
    if (text === this.lastSpoken) return;

    // Cancel any ongoing speech
    window.speechSynthesis.cancel();

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = this.rate;
    utterance.pitch = 1.0;
    
    // Try to find a nice robotic/futuristic voice if available
    const voices = window.speechSynthesis.getVoices();
    const preferredVoice = voices.find(v => v.name.includes('Google') || v.name.includes('Female'));
    if (preferredVoice) utterance.voice = preferredVoice;

    window.speechSynthesis.speak(utterance);
    this.lastSpoken = text;
  }
}

export const speechService = new SpeechService();

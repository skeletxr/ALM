
import os
import sys
import json
import soundfile as sf
import math
import numpy as np
import speech_recognition as sr
from transformers import pipeline
import requests
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get audio file from command line argument or use default
if len(sys.argv) > 1:
    audio_file = sys.argv[1]
else:
    audio_file = "cooked.wav"
    print("No audio file specified. Using default: cooked.wav")
    print("Usage: python transformer.py <path_to_audio_file>\n")

# Print total length of audio first
print("="*60)
print("AUDIO ANALYSIS")
print("="*60)
try:
    with sf.SoundFile(audio_file) as f:
        duration = len(f) / f.samplerate
    print(f"\nTotal audio length: {duration:.2f} seconds")
    print(f"Audio file: {audio_file}")
except Exception as e:
    print(f"Error reading audio duration: {e}")

print("\n" + "="*60 + "\n")

# Initialize the audio classification pipeline
classifier = pipeline("audio-classification", model="MIT/ast-finetuned-audioset-10-10-0.4593")

# === OVERALL AUDIO CLASSIFICATION ===
print("=== Overall Audio Classification ===")
print("Analyzing entire audio file...\n")
try:
    result = classifier(audio_file)
    # Filter out results with very low confidence (below 0.05%)
    filtered_result = [item for item in result if item['score'] > 0.0005]
    
    if filtered_result:
        print(f"{'Label':<40} {'Score':<10} {'Usage %'}")
        print("-" * 60)
        for item in filtered_result:
            label = item['label']
            score = item['score']
            confidence_pct = score * 100
            print(f"{label:<40} {score:<10.4f} {confidence_pct:>6.2f}%")
    else:
        print("No significant audio classifications found.")
except Exception as e:
    print(f"Error during overall classification: {e}")

print("\n" + "="*60 + "\n")

# === SPEECH TRANSCRIPTION ===
print("=== Speech Transcription ===")

def transcribe_with_elevenlabs(audio_file_path):
    """Transcribing audio using API"""
    api_key = os.getenv("ELEVENLABS_API_KEY")
    
    if not api_key:
        return None, " API key not found. Please set ELEVENLABS_API_KEY in your .env file"
    
    url = "https://api.elevenlabs.io/v1/speech-to-text"
    
    headers = {
        "xi-api-key": api_key
    }
    
    try:
        with open(audio_file_path, 'rb') as audio_file_handle:
            files = {
                'file': (os.path.basename(audio_file_path), audio_file_handle, 'audio/wav')
            }
            data = {
                'model_id': 'scribe_v1'
            }
            print("Sending audio to API...")
            response = requests.post(url, headers=headers, files=files, data=data)
            if response.status_code == 200:
                result = response.json()
                return result.get('text', ''), None
            else:
                error_msg = f"API Error {response.status_code}: {response.text}"
                return None, error_msg
                
    except FileNotFoundError:
        return None, f"Audio file not found: {audio_file_path}"
    except Exception as e:
        return None, f"Error during transcription: {str(e)}"

# Try ElevenLabs transcription
transcription, error = transcribe_with_elevenlabs(audio_file)

if transcription:
    with open("transcription.txt", "w", encoding="utf-8") as f:
        f.write(transcription)
    print(f"Transcription: {transcription}")
    print("Transcription saved to transcription.txt")
elif error:
    print(f"ElevenLabs transcription failed: {error}")
    print("\nFalling back to Google Web Speech API...")
    
    # Fallback to Google Web Speech API
    recognizer = sr.Recognizer()
    try:
        with sr.AudioFile(audio_file) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio_data = recognizer.record(source)
            print("Attempting Google transcription...")
            transcription = recognizer.recognize_google(audio_data, show_all=False)
            with open("transcription.txt", "w", encoding="utf-8") as f:
                f.write(transcription)
            print(f"Transcription: {transcription}")
            print("Transcription saved to transcription.txt")
    except sr.UnknownValueError:
        print("Google Web Speech could not understand the audio")
    except sr.RequestError as e:
        print(f"Could not request results from Google Web Speech; {e}")
    except Exception as e:
        print(f"Error during transcription: {e}")

print("\n" + "="*60 + "\n")

# === AUDIO CLASSIFICATION BY SEGMENT ===
print("=== Audio Classification by Time Segment ===")
print("Analyzing 2-second segments...\n")
try:
    # Read audio data
    data, samplerate = sf.read(audio_file)
    total_duration = len(data) / samplerate
    segment_length = 2.0  # seconds per segment
    num_segments = math.ceil(total_duration / segment_length)
    
    print(f"{'Time Range':<20} {'Top Label':<30} {'Confidence'}")
    print("-" * 60)
    
    for i in range(num_segments):
        start_time = i * segment_length
        end_time = min((i + 1) * segment_length, total_duration)
        start_sample = int(start_time * samplerate)
        end_sample = int(end_time * samplerate)
        segment = data[start_sample:end_sample]
        # Save temp segment
        temp_file = f"_temp_segment_{i}.wav"
        sf.write(temp_file, segment, samplerate)
        # Classify segment
        try:
            seg_result = classifier(temp_file)
            top_label = seg_result[0]['label']
            top_score = seg_result[0]['score']
            time_range = f"{start_time:.2f}s - {end_time:.2f}s"
            print(f"{time_range:<20} {top_label:<30} {top_score*100:>5.2f}%")
        except Exception as e:
            print(f"{start_time:.2f}s - {end_time:.2f}s: Classification error: {e}")
        # Remove temp file
        if os.path.exists(temp_file):
            os.remove(temp_file)
except Exception as e:
    print(f"Error during segment classification: {e}")

print("\n" + "="*60)
print("Analysis complete!")
print("="*60)
from flask import Flask, render_template, request, redirect, url_for, flash
from PIL import Image
import os
import tempfile

app = Flask(__name__)
app.secret_key = 'your_secret_key'

# Tentukan direktori Downloads pengguna
downloads_folder = os.path.expanduser("~/Downloads")

# Caesar Cipher encryption
def caesar_encrypt(text, shift):
    encrypted = ""
    for char in text:
        if char.isalpha():
            shift_char = 65 if char.isupper() else 97
            encrypted += chr((ord(char) - shift_char + shift) % 26 + shift_char)
        else:
            encrypted += char
    return encrypted

# Caesar Cipher decryption
def caesar_decrypt(text, shift):
    return caesar_encrypt(text, -shift)

# Convert text to binary
def text_to_binary(text):
    return ''.join(format(ord(char), '08b') for char in text)

# Convert binary to text
def binary_to_text(binary):
    if len(binary) % 8 != 0:
        raise ValueError("Panjang biner tidak valid untuk konversi.")
    return ''.join(chr(int(binary[i:i+8], 2)) for i in range(0, len(binary), 8))

# Encode message into image
def encode_image(image_path, message, shift, output_path):
    try:
        img = Image.open(image_path)
    except FileNotFoundError:
        return "Error: File gambar tidak ditemukan."

    if img.mode not in ['RGB', 'L']:
        img = img.convert('RGB')  # paksa ke RGB jika format lain

    encrypted_message = caesar_encrypt(message, shift)
    binary_message = text_to_binary(encrypted_message) + '1111111111111110'  # EOF marker

    # Hitung kapasitas
    channel_count = 3 if img.mode == 'RGB' else 1
    if len(binary_message) > img.width * img.height * channel_count:
        return "Error: Pesan terlalu panjang untuk gambar ini."

    data_index = 0
    data_len = len(binary_message)

    for x in range(img.width):
        for y in range(img.height):
            pixel = img.getpixel((x, y))
            if img.mode == 'RGB':
                pixel = list(pixel)
            else:  # L mode
                pixel = [pixel]
            for n in range(len(pixel)):
                if data_index < data_len:
                    pixel[n] = pixel[n] & ~1 | int(binary_message[data_index])
                    data_index += 1
            if img.mode == 'RGB':
                img.putpixel((x, y), tuple(pixel))
            else:
                img.putpixel((x, y), pixel[0])
            if data_index >= data_len:
                break
        if data_index >= data_len:
            break

    img.save(output_path)
    return None  # No error


# Decode message from image
def decode_image(image_path, shift):
    try:
        img = Image.open(image_path)
    except FileNotFoundError:
        flash(f"Error: File gambar '{image_path}' tidak ditemukan.")
        return None

    if img.mode not in ['RGB', 'L']:
        img = img.convert('RGB')

    binary_message = ""
    binary_pixels = []

    for x in range(img.width):
        for y in range(img.height):
            pixel = img.getpixel((x, y))
            if img.mode == 'RGB':
                pixel = list(pixel)
            else:
                pixel = [pixel]
            pixel_binary = [format(channel, '08b') for channel in pixel]
            binary_pixels.append(pixel_binary)
            for n in range(len(pixel)):
                binary_message += str(pixel[n] & 1)
            if binary_message[-16:] == '1111111111111110':
                core_binary = binary_message[:-16]
                core_binary = core_binary[:len(core_binary) - (len(core_binary) % 8)]
                encrypted_message = binary_to_text(core_binary)
                decrypted_message = caesar_decrypt(encrypted_message, shift)

                flash(f"Pesan terenkripsi yang ditemukan: {encrypted_message}")
                flash(f"Pesan terdekripsi: {decrypted_message}")
                flash(f"Biner piksel yang diproses: {binary_pixels[:100]} ...")
                return decrypted_message, encrypted_message, binary_message, binary_pixels[:100], binary_pixels[-100:]

    return "Tidak ada pesan tersembunyi.", "", "", [], []


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/hide_message', methods=['POST'])
def hide_message():
    image = request.files['image']
    message = request.form['message']
    password = request.form['password']
    
    shift_key = int(password) if password.isdigit() else 3

    with tempfile.NamedTemporaryFile(delete=False) as tmp_image_file:
        image_path = tmp_image_file.name
        image.save(image_path)

    output_path = os.path.join(downloads_folder, 'steganography.png')

    error = encode_image(image_path, message, shift_key, output_path)

    os.remove(image_path)

    if error:
        flash(error)
    else:
        flash(f"Gambar dengan pesan tersembunyi disimpan di {output_path}")

    return redirect(url_for('index'))



@app.route('/extract_message', methods=['POST'])
def extract_message():
    image = request.files['image']
    password = request.form['password']
    
    shift_key = int(password) if password.isdigit() else 3
    
    # Gunakan TemporaryFile untuk menghindari penyimpanan gambar di direktori aplikasi
    with tempfile.NamedTemporaryFile(delete=False) as tmp_image_file:
        image_path = tmp_image_file.name
        image.save(image_path)

    # Ekstrak pesan dari gambar
    decoded_message, encrypted_message, binary_message, binary_pixels_before, binary_pixels_after = decode_image(image_path, shift_key)
    
    # Hapus gambar sementara setelah diproses
    os.remove(image_path)

    if decoded_message:
        flash(f"Pesan yang ditemukan: {decoded_message}")
    
    # Pass the decoded message to the template to show it in the input field
    return render_template('index.html', extracted_message=decoded_message, 
                           encrypted_message=encrypted_message, 
                           binary_message=binary_message,
                           binary_pixels_before=binary_pixels_before,
                           binary_pixels_after=binary_pixels_after)

if __name__ == '__main__':
    app.run(debug=True)

import googlemaps
import time

def get_client(api_key):
    try:
        return googlemaps.Client(key=api_key)
    except ValueError as e:
        raise Exception(f"Geçersiz API Anahtarı: {str(e)}")

def get_coordinates(client, region_name):
    """Verilen bölge isminin enlem ve boylamını döndürür."""
    geocode_result = client.geocode(region_name)
    if not geocode_result:
        raise Exception("Bölge bulunamadı. Lütfen daha belirgin bir isim girin.")
    
    location = geocode_result[0]['geometry']['location']
    return location['lat'], location['lng']

def get_places_in_region(client, location, radius, place_type=None, keyword=None):
    """Belirtilen koordinat ve yarıçapta işletmeleri bulur. Birden fazla sayfa varsa hepsini çeker."""
    places = []
    
    # nearby_search kullanımı
    try:
        results = client.places_nearby(
            location=location,
            radius=radius,
            type=place_type,
            keyword=keyword
        )
        
        places.extend(results.get('results', []))
        
        # Sonraki sayfalar (pagination) - Google her seferinde max 20, toplamda 60 sonuç döner.
        while 'next_page_token' in results:
            # Google API gereği next_page_token hemen aktifleşmeyebilir, kısa bir bekleme gerekir.
            time.sleep(2) 
            results = client.places_nearby(
                page_token=results['next_page_token']
            )
            places.extend(results.get('results', []))
            
    except Exception as e:
        raise Exception(f"Arama sırasında hata: {str(e)}")
        
    return places

def filter_places_without_website(client, places):
    """İşletmelerin detaylarını alıp, websitesi olmayanları ve iletişim bilgilerini döndürür."""
    filtered_places = []
    
    for place in places:
        place_id = place.get('place_id')
        if not place_id:
            continue
            
        try:
            # Sadece ihtiyacımız olan alanları (fields) çekerek API maliyetini düşürüyoruz.
            details = client.place(
                place_id=place_id,
                fields=['name', 'formatted_address', 'formatted_phone_number', 'website', 'url']
            )
            
            result = details.get('result', {})
            
            # Eğer websitesi yoksa listeye ekle
            if 'website' not in result:
                filtered_places.append({
                    'İşletme Adı': result.get('name', place.get('name', 'Bilinmiyor')),
                    'Adres': result.get('formatted_address', place.get('vicinity', 'Bilinmiyor')),
                    'Telefon': result.get('formatted_phone_number', 'Belirtilmemiş'),
                    'Google Haritalar Linki': result.get('url', f"https://www.google.com/maps/place/?q=place_id:{place_id}")
                })
        except Exception as e:
            print(f"Detay alınırken hata (Place ID: {place_id}): {str(e)}")
            continue
            
    return filtered_places


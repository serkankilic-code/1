import streamlit as st
import pandas as pd
from scanner import get_client, get_coordinates, get_places_in_region, filter_places_without_website

# Sayfa Ayarları
st.set_page_config(
    page_title="MapScanner - Web Sitesiz İşletme Bulucu",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for UI Aesthetics (Dark/Light mode uyumlu)
st.markdown("""
<style>
    .stButton>button {
        background-color: #10B981;
        color: white;
        border-radius: 8px;
        padding: 0.5rem 1rem;
        font-weight: bold;
        border: none;
        transition: all 0.3s ease;
    }
    .stButton>button:hover {
        background-color: #059669;
        box-shadow: 0 4px 8px rgba(0,0,0,0.2);
        transform: translateY(-2px);
        color: white;
    }
</style>
""", unsafe_allow_html=True)


def main():
    st.title("🗺️ MapScanner")
    st.markdown("### Belirli bir bölgedeki **web sitesi olmayan** işletmeleri keşfedin.")

    # Sidebar for Inputs
    with st.sidebar:
        st.header("⚙️ Arama Ayarları")
        
        api_key = st.text_input("Google Maps API Anahtarı", type="password", help="Google Cloud Console'dan aldığınız API anahtarını girin.")
        
        st.markdown("---")
        
        region = st.text_input("Bölge / Şehir", placeholder="Örn: Kadıköy, İstanbul", help="Arama yapmak istediğiniz merkezi noktayı yazın.")
        radius = st.slider("Arama Yarıçapı (metre)", min_value=500, max_value=5000, value=1000, step=500, help="Girdiğiniz merkez etrafında ne kadar genişlikte arama yapılsın?")
        
        # Sık kullanılan işletme türleri
        place_types = {
            "Tümü (Genel Arama)": None,
            "Restoran": "restaurant",
            "Kafe": "cafe",
            "Mağaza": "store",
            "Güzellik Salonu / Kuaför": "beauty_salon",
            "Sağlık (Klinik/Eczane vs.)": "health",
            "Diş Hekimi": "dentist",
            "Emlakçı": "real_estate_agency",
            "Oto Tamir": "car_repair",
            "Spor Salonu": "gym",
            "Süpermarket / Bakkal": "supermarket"
        }
        
        selected_type_label = st.selectbox("İşletme Kategorisi", options=list(place_types.keys()))
        selected_type = place_types[selected_type_label]
        
        keyword = st.text_input("Ek Anahtar Kelime (Opsiyonel)", placeholder="Örn: Dönerci, Butik", help="Belirli bir kelime geçen işletmeleri aramak için.")
        
        require_phone = st.checkbox("Sadece telefonu olanları göster", value=True, help="Telefon numarası bulunmayan işletmeleri sonuçlardan çıkarır.")
        
        search_button = st.button("🔍 İşletmeleri Tara", use_container_width=True)

    # Main Area Logic
    if search_button:
        if not api_key:
            st.error("Lütfen sol menüden geçerli bir Google Maps API Anahtarı girin.")
            return
        if not region:
            st.error("Lütfen arama yapmak için bir bölge girin.")
            return

        with st.spinner(f"'{region}' bölgesi için veriler çekiliyor. Bu işlem sonuç sayısına göre biraz sürebilir..."):
            try:
                # 1. Initialize Client
                client = get_client(api_key)
                
                # 2. Get Coordinates
                st.info("Bölge koordinatları bulunuyor...")
                lat, lng = get_coordinates(client, region)
                location = (lat, lng)
                
                # 3. Search Places
                st.info("İşletmeler taranıyor...")
                places = get_places_in_region(client, location, radius, place_type=selected_type, keyword=keyword if keyword else None)
                
                if not places:
                    st.warning("Bu kriterlere uygun işletme bulunamadı.")
                    return
                    
                st.write(f"Toplam **{len(places)}** işletme bulundu. Web sitesi olmayanlar filtreleniyor ve detaylar alınıyor...")
                
                # Progress bar for details fetching
                progress_bar = st.progress(0)
                status_text = st.empty()
                
                # 4. Filter and Get Details
                filtered_results = []
                total_places = len(places)
                
                # We will process places manually here to update the progress bar, instead of calling the bulk function directly
                for i, place in enumerate(places):
                    place_id = place.get('place_id')
                    if place_id:
                        try:
                            details = client.place(
                                place_id=place_id,
                                fields=['name', 'formatted_address', 'formatted_phone_number', 'website', 'url', 'rating', 'user_ratings_total']
                            )
                            result = details.get('result', {})
                            
                            if 'website' not in result:
                                phone = result.get('formatted_phone_number')
                                if require_phone and not phone:
                                    continue  # Telefonu yoksa ve filtre açıksa bu işletmeyi atla

                                filtered_results.append({
                                    'İşletme Adı': result.get('name', place.get('name', 'Bilinmiyor')),
                                    'Adres': result.get('formatted_address', place.get('vicinity', 'Bilinmiyor')),
                                    'Telefon': result.get('formatted_phone_number', 'Belirtilmemiş'),
                                    'Puan': result.get('rating', place.get('rating', 'Belirtilmemiş')),
                                    'Yorum Sayısı': result.get('user_ratings_total', place.get('user_ratings_total', 0)),
                                    'Google Haritalar Linki': result.get('url', f"https://www.google.com/maps/place/?q=place_id:{place_id}")
                                })
                        except Exception as e:
                            pass
                    
                    # Update progress
                    progress = (i + 1) / total_places
                    progress_bar.progress(progress)
                    status_text.text(f"İşleniyor: {i+1} / {total_places}")
                
                progress_bar.empty()
                status_text.empty()
                
                # 5. Display Results
                if not filtered_results:
                    st.success("Taranan tüm işletmelerin bir web sitesi bulunuyor!")
                else:
                    df = pd.DataFrame(filtered_results)
                    
                    # Dashboard Metrics (Streamlit Native - Gece/Gündüz moduna otomatik uyar)
                    col1, col2, col3 = st.columns(3)
                    col1.metric(label="Toplam Taranan", value=total_places)
                    col2.metric(label="Web Sitesi Olmayanlar", value=len(filtered_results))
                    col3.metric(label="Hedef Kitle Oranı", value=f"{int((len(filtered_results)/total_places)*100)}%")

                    st.markdown("### 📋 Sonuç Listesi")
                    st.dataframe(df, use_container_width=True, height=600)
                    
                    # Export CSV
                    csv = df.to_csv(index=False).encode('utf-8')
                    st.download_button(
                        label="📥 Sonuçları CSV Olarak İndir",
                        data=csv,
                        file_name=f'websitesi_olmayanlar_{region.replace(" ", "_")}.csv',
                        mime='text/csv',
                    )
                    
            except Exception as e:
                st.error(f"Hata oluştu: {str(e)}")

if __name__ == "__main__":
    main()

import sqlite3
import logging
from datetime import datetime, timedelta
from typing import Optional, List, Tuple, Dict

# Set up logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

DB_PATH = "studybot.db"

class Database:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self.conn = None
        self.cur = None
        self._init_connection()
        
    def _init_connection(self):
        """Initialize database connection"""
        try:
            self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self.conn.row_factory = sqlite3.Row
            self.cur = self.conn.cursor()
            self.init_db()
            logger.info("✅ Database connection established")
        except sqlite3.Error as e:
            logger.error(f"❌ Database connection failed: {e}")
            raise

    def init_db(self):
        """Initialize database tables"""
        try:
            # Users table - UPDATED with weekly_points
            self.cur.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    first_seen TEXT NOT NULL,
                    last_active TEXT NOT NULL,
                    points INTEGER DEFAULT 0,
                    weekly_points INTEGER DEFAULT 0,  -- NEW COLUMN for weekly rewards
                    premium INTEGER DEFAULT 0,
                    premium_expiry TEXT,
                    total_uploads INTEGER DEFAULT 0,
                    total_searches INTEGER DEFAULT 0,
                    last_weekly_reset TEXT  -- Track when weekly points were last reset
                )
            """)
            
            # Notes table
            self.cur.execute("""
                CREATE TABLE IF NOT EXISTS notes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    class TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    title TEXT NOT NULL,
                    file_id TEXT NOT NULL,
                    file_name TEXT,
                    uploaded_by INTEGER NOT NULL,
                    upload_date TEXT NOT NULL,
                    downloads INTEGER DEFAULT 0,
                    is_active INTEGER DEFAULT 1
                )
            """)
            
            # Weekly winners history table - NEW TABLE
            self.cur.execute("""
                CREATE TABLE IF NOT EXISTS weekly_winners (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT,
                    week_start_date TEXT NOT NULL,
                    rank INTEGER NOT NULL,
                    weekly_points INTEGER NOT NULL,
                    reward_points INTEGER DEFAULT 0,
                    reward_premium_days INTEGER DEFAULT 0,
                    awarded_date TEXT NOT NULL,
                    FOREIGN KEY (user_id) REFERENCES users(user_id)
                )
            """)
            
            # Create indexes for better performance
            self.cur.execute("CREATE INDEX IF NOT EXISTS idx_notes_subject ON notes(subject)")
            self.cur.execute("CREATE INDEX IF NOT EXISTS idx_notes_class ON notes(class)")
            self.cur.execute("CREATE INDEX IF NOT EXISTS idx_notes_uploaded_by ON notes(uploaded_by)")
            self.cur.execute("CREATE INDEX IF NOT EXISTS idx_users_premium ON users(premium, premium_expiry)")
            self.cur.execute("CREATE INDEX IF NOT EXISTS idx_users_weekly_points ON users(weekly_points)")
            self.cur.execute("CREATE INDEX IF NOT EXISTS idx_weekly_winners_date ON weekly_winners(week_start_date)")
            
            self.conn.commit()
            logger.info("✅ Database tables initialized successfully")
            
        except sqlite3.Error as e:
            logger.error(f"❌ Database initialization error: {e}")
            raise

    def add_user(self, user) -> bool:
        """Add or update user in database"""
        try:
            user_id = user.id
            username = user.username or ""
            first_name = user.first_name or ""
            last_name = user.last_name or ""
            now = datetime.now().isoformat()
            
            # Check if user exists
            self.cur.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
            existing_user = self.cur.fetchone()
            
            if existing_user:
                # Update existing user
                self.cur.execute("""
                    UPDATE users 
                    SET username = ?, first_name = ?, last_name = ?, last_active = ?
                    WHERE user_id = ?
                """, (username, first_name, last_name, now, user_id))
            else:
                # Insert new user
                self.cur.execute("""
                    INSERT INTO users 
                    (user_id, username, first_name, last_name, first_seen, last_active, last_weekly_reset) 
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (user_id, username, first_name, last_name, now, now, now))
            
            self.conn.commit()
            logger.info(f"✅ User {user_id} added/updated successfully")
            return True
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error adding user {user_id}: {e}")
            return False

    def save_note(self, cls: str, subject: str, title: str, file_id: str, user_id: int, file_name: str = None) -> bool:
        """Save note to database and update user stats - UPDATED with weekly points"""
        try:
            upload_date = datetime.now().isoformat()
            
            # Insert note
            self.cur.execute("""
                INSERT INTO notes 
                (class, subject, title, file_id, file_name, uploaded_by, upload_date) 
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (cls, subject, title, file_id, file_name, user_id, upload_date))
            
            # Update user points and upload count - UPDATED with weekly points
            self.cur.execute("""
                UPDATE users 
                SET points = points + 10, 
                    weekly_points = weekly_points + 10, 
                    total_uploads = total_uploads + 1, 
                    last_active = ?
                WHERE user_id = ?
            """, (upload_date, user_id))
            
            self.conn.commit()
            logger.info(f"✅ Note '{title}' saved for user {user_id} (+10 weekly points)")
            return True
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error saving note for user {user_id}: {e}")
            return False

    def search_notes(self, topic: str, limit: int = 20) -> List[Tuple]:
        """Search notes by topic (subject or title)"""
        try:
            search_term = f"%{topic}%"
            
            self.cur.execute("""
                SELECT class, subject, title, file_id 
                FROM notes 
                WHERE is_active = 1 
                AND (LOWER(subject) LIKE LOWER(?) OR LOWER(title) LIKE LOWER(?))
                ORDER BY upload_date DESC
                LIMIT ?
            """, (search_term, search_term, limit))
            
            results = self.cur.fetchall()
            
            # Convert to list of tuples for backward compatibility
            notes_list = []
            for row in results:
                notes_list.append((row['class'], row['subject'], row['title'], row['file_id']))
            
            logger.info(f"🔍 Search for '{topic}' found {len(notes_list)} results")
            return notes_list
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error searching notes: {e}")
            return []

    def add_points(self, user_id: int, points: int) -> bool:
        """Add points to user - UPDATED with weekly points"""
        try:
            self.cur.execute("""
                UPDATE users SET points = points + ?, weekly_points = weekly_points + ? WHERE user_id = ?
            """, (points, points, user_id))
            
            self.conn.commit()
            logger.info(f"✅ Added {points} points to user {user_id}")
            return True
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error adding points to user {user_id}: {e}")
            return False

    def get_profile(self, user_id: int) -> Optional[Tuple]:
        """Get user profile data - UPDATED with weekly points"""
        try:
            self.cur.execute("""
                SELECT points, weekly_points, premium, premium_expiry, total_uploads, total_searches 
                FROM users WHERE user_id = ?
            """, (user_id,))
            
            result = self.cur.fetchone()
            if result:
                return (
                    result['points'], 
                    result['weekly_points'], 
                    result['premium'], 
                    result['premium_expiry'],
                    result['total_uploads'],
                    result['total_searches']
                )
            return None
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error getting profile for user {user_id}: {e}")
            return None

    def is_premium(self, user_id: int) -> bool:
        """Check if user has active premium subscription"""
        try:
            self.cur.execute("""
                SELECT premium, premium_expiry FROM users WHERE user_id = ?
            """, (user_id,))
            
            result = self.cur.fetchone()
            if not result:
                return False
            
            premium, expiry = result['premium'], result['premium_expiry']
            
            if premium and expiry:
                try:
                    expiry_date = datetime.fromisoformat(expiry)
                    if datetime.now() <= expiry_date:
                        return True
                    else:
                        # Premium expired, update user
                        self.cur.execute("""
                            UPDATE users SET premium = 0, premium_expiry = NULL 
                            WHERE user_id = ?
                        """, (user_id,))
                        self.conn.commit()
                        logger.info(f"⚠️ Premium expired for user {user_id}")
                except ValueError:
                    # Invalid date format
                    self.cur.execute("UPDATE users SET premium = 0, premium_expiry = NULL WHERE user_id = ?", (user_id,))
                    self.conn.commit()
            
            return False
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error checking premium status for user {user_id}: {e}")
            return False

    def set_premium(self, user_id: int, days: int = 30) -> bool:
        """Set user as premium for specified days"""
        try:
            expiry_date = datetime.now() + timedelta(days=days)
            expiry_iso = expiry_date.isoformat()
            
            self.cur.execute("""
                UPDATE users SET premium = 1, premium_expiry = ? 
                WHERE user_id = ?
            """, (expiry_iso, user_id))
            
            self.conn.commit()
            logger.info(f"💎 User {user_id} set as Premium for {days} days")
            return True
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error setting premium for user {user_id}: {e}")
            return False

    def get_total_stats(self) -> Dict:
        """Get overall bot statistics"""
        try:
            # Total users
            self.cur.execute("SELECT COUNT(*) FROM users")
            total_users = self.cur.fetchone()[0]
            
            # Total notes
            self.cur.execute("SELECT COUNT(*) FROM notes WHERE is_active = 1")
            total_notes = self.cur.fetchone()[0]
            
            # Total premium users
            self.cur.execute("SELECT COUNT(*) FROM users WHERE premium = 1")
            premium_users = self.cur.fetchone()[0]
            
            # Total points distributed
            self.cur.execute("SELECT SUM(points) FROM users")
            total_points = self.cur.fetchone()[0] or 0
            
            # Total weekly points (current week)
            self.cur.execute("SELECT SUM(weekly_points) FROM users")
            total_weekly_points = self.cur.fetchone()[0] or 0
            
            # Active users this week (with weekly points)
            self.cur.execute("SELECT COUNT(*) FROM users WHERE weekly_points > 0")
            active_weekly_users = self.cur.fetchone()[0]
            
            return {
                'total_users': total_users,
                'total_notes': total_notes,
                'premium_users': premium_users,
                'total_points': total_points,
                'total_weekly_points': total_weekly_points,
                'active_weekly_users': active_weekly_users
            }
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error getting total stats: {e}")
            return {
                'total_users': 0,
                'total_notes': 0,
                'premium_users': 0,
                'total_points': 0,
                'total_weekly_points': 0,
                'active_weekly_users': 0
            }

    def get_weekly_leaderboard(self, limit: int = 10) -> List[Dict]:
        """Get weekly leaderboard - NEW FUNCTION"""
        try:
            self.cur.execute("""
                SELECT user_id, username, first_name, weekly_points, points, premium 
                FROM users 
                WHERE weekly_points > 0
                ORDER BY weekly_points DESC 
                LIMIT ?
            """, (limit,))
            
            leaderboard = []
            for row in self.cur.fetchall():
                leaderboard.append({
                    'user_id': row['user_id'],
                    'username': row['username'],
                    'first_name': row['first_name'],
                    'weekly_points': row['weekly_points'],
                    'total_points': row['points'],
                    'premium': bool(row['premium'])
                })
            return leaderboard
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error getting weekly leaderboard: {e}")
            return []

    def reset_weekly_points(self) -> bool:
        """Reset all weekly points - NEW FUNCTION"""
        try:
            now = datetime.now().isoformat()
            self.cur.execute("UPDATE users SET weekly_points = 0, last_weekly_reset = ?", (now,))
            self.conn.commit()
            logger.info("✅ Weekly points reset successfully")
            return True
        except sqlite3.Error as e:
            logger.error(f"❌ Error resetting weekly points: {e}")
            return False

    def record_weekly_winners(self, winners: List[Dict]) -> bool:
        """Record weekly winners in history - NEW FUNCTION"""
        try:
            week_start = datetime.now().strftime("%Y-%m-%d")
            awarded_date = datetime.now().isoformat()
            
            for winner in winners:
                self.cur.execute("""
                    INSERT INTO weekly_winners 
                    (user_id, username, week_start_date, rank, weekly_points, reward_points, reward_premium_days, awarded_date)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    winner['user_id'],
                    winner['username'],
                    week_start,
                    winner['rank'],
                    winner['weekly_points'],
                    winner.get('reward_points', 0),
                    winner.get('reward_premium_days', 0),
                    awarded_date
                ))
            
            self.conn.commit()
            logger.info(f"✅ Recorded {len(winners)} weekly winners")
            return True
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error recording weekly winners: {e}")
            return False

    def get_last_weekly_winners(self, limit: int = 5) -> List[Dict]:
        """Get last week's winners - NEW FUNCTION"""
        try:
            self.cur.execute("""
                SELECT w.user_id, w.username, w.rank, w.weekly_points, w.reward_points, w.reward_premium_days, w.week_start_date,
                       u.first_name
                FROM weekly_winners w
                LEFT JOIN users u ON w.user_id = u.user_id
                ORDER BY w.week_start_date DESC, w.rank ASC
                LIMIT ?
            """, (limit * 10,))  # Get top 10 from last weeks
            
            results = self.cur.fetchall()
            
            # Group by week
            weekly_winners = {}
            for row in results:
                week = row['week_start_date']
                if week not in weekly_winners:
                    weekly_winners[week] = []
                
                weekly_winners[week].append({
                    'user_id': row['user_id'],
                    'username': row['username'] or row['first_name'],
                    'rank': row['rank'],
                    'weekly_points': row['weekly_points'],
                    'reward_points': row['reward_points'],
                    'reward_premium_days': row['reward_premium_days']
                })
            
            # Return only the latest week's winners
            if weekly_winners:
                latest_week = max(weekly_winners.keys())
                return weekly_winners[latest_week][:limit]
            return []
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error getting last weekly winners: {e}")
            return []

    def get_user_rank(self, user_id: int) -> Dict:
        """Get user's current weekly rank - NEW FUNCTION"""
        try:
            # Get user's weekly points
            self.cur.execute("SELECT weekly_points FROM users WHERE user_id = ?", (user_id,))
            user_result = self.cur.fetchone()
            
            if not user_result or user_result['weekly_points'] == 0:
                return {'rank': None, 'weekly_points': 0, 'total_users': 0}
            
            user_weekly_points = user_result['weekly_points']
            
            # Count how many users have more weekly points (this gives the rank)
            self.cur.execute("""
                SELECT COUNT(*) + 1 as rank
                FROM users 
                WHERE weekly_points > ?
            """, (user_weekly_points,))
            
            rank_result = self.cur.fetchone()
            rank = rank_result['rank'] if rank_result else None
            
            # Get total active users this week
            self.cur.execute("SELECT COUNT(*) as total FROM users WHERE weekly_points > 0")
            total_result = self.cur.fetchone()
            total_users = total_result['total'] if total_result else 0
            
            return {
                'rank': rank,
                'weekly_points': user_weekly_points,
                'total_users': total_users
            }
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error getting user rank: {e}")
            return {'rank': None, 'weekly_points': 0, 'total_users': 0}

    def get_user_stats(self, user_id: int) -> Dict:
        """Get comprehensive user statistics"""
        try:
            # User basic info
            self.cur.execute("""
                SELECT username, first_name, points, weekly_points, premium, premium_expiry, 
                       total_uploads, total_searches, first_seen, last_active
                FROM users WHERE user_id = ?
            """, (user_id,))
            
            user_data = self.cur.fetchone()
            if not user_data:
                return {}
            
            # Get user rank
            rank_info = self.get_user_rank(user_id)
            
            # Get user's notes stats
            self.cur.execute("""
                SELECT 
                    COUNT(*) as total_notes,
                    COUNT(DISTINCT subject) as subjects_covered,
                    COUNT(DISTINCT class) as classes_covered,
                    SUM(downloads) as total_downloads
                FROM notes 
                WHERE uploaded_by = ? AND is_active = 1
            """, (user_id,))
            
            note_stats = self.cur.fetchone()
            
            return {
                'username': user_data['username'],
                'first_name': user_data['first_name'],
                'points': user_data['points'],
                'weekly_points': user_data['weekly_points'],
                'premium': bool(user_data['premium']),
                'premium_expiry': user_data['premium_expiry'],
                'total_uploads': user_data['total_uploads'],
                'total_searches': user_data['total_searches'],
                'first_seen': user_data['first_seen'],
                'last_active': user_data['last_active'],
                'weekly_rank': rank_info['rank'],
                'total_weekly_users': rank_info['total_users'],
                'total_notes': note_stats['total_notes'] if note_stats else 0,
                'subjects_covered': note_stats['subjects_covered'] if note_stats else 0,
                'classes_covered': note_stats['classes_covered'] if note_stats else 0,
                'total_downloads': note_stats['total_downloads'] if note_stats else 0
            }
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error getting user stats: {e}")
            return {}

    def get_recent_users(self, limit: int = 10) -> List[Dict]:
        """Get recently active users"""
        try:
            self.cur.execute("""
                SELECT user_id, username, first_name, points, weekly_points, premium, last_active 
                FROM users 
                ORDER BY last_active DESC 
                LIMIT ?
            """, (limit,))
            
            users = []
            for row in self.cur.fetchall():
                users.append({
                    'user_id': row['user_id'],
                    'username': row['username'],
                    'first_name': row['first_name'],
                    'points': row['points'],
                    'weekly_points': row['weekly_points'],
                    'premium': bool(row['premium']),
                    'last_active': row['last_active']
                })
            return users
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error getting recent users: {e}")
            return []

    def get_top_uploaders(self, limit: int = 10) -> List[Dict]:
        """Get top uploaders - NEW FUNCTION"""
        try:
            self.cur.execute("""
                SELECT user_id, username, first_name, total_uploads, points, weekly_points
                FROM users 
                ORDER BY total_uploads DESC 
                LIMIT ?
            """, (limit,))
            
            uploaders = []
            for row in self.cur.fetchall():
                uploaders.append({
                    'user_id': row['user_id'],
                    'username': row['username'],
                    'first_name': row['first_name'],
                    'total_uploads': row['total_uploads'],
                    'points': row['points'],
                    'weekly_points': row['weekly_points']
                })
            return uploaders
            
        except sqlite3.Error as e:
            logger.error(f"❌ Error getting top uploaders: {e}")
            return []

    def close(self):
        """Close database connection"""
        if self.conn:
            self.conn.close()
            logger.info("✅ Database connection closed")

# Create global instance
db = Database()

# Simple functions for main.py compatibility
def init_db():
    """Initialize database - just returns True for compatibility"""
    return True

def add_user(user):
    return db.add_user(user)

def save_note(cls, subject, title, file_id, user_id, file_name=None):
    return db.save_note(cls, subject, title, file_id, user_id, file_name)

def search_notes(topic):
    return db.search_notes(topic)

def add_points(user_id, points):
    return db.add_points(user_id, points)

def get_profile(user_id):
    return db.get_profile(user_id)

def is_premium(user_id):
    return db.is_premium(user_id)

def set_premium(user_id, days=30):
    return db.set_premium(user_id, days)

def get_total_stats():
    return db.get_total_stats()

def get_weekly_leaderboard(limit=10):
    return db.get_weekly_leaderboard(limit)

def reset_weekly_points():
    return db.reset_weekly_points()

def record_weekly_winners(winners):
    return db.record_weekly_winners(winners)

def get_last_weekly_winners(limit=5):
    return db.get_last_weekly_winners(limit)

def get_user_rank(user_id):
    return db.get_user_rank(user_id)

def get_user_stats(user_id):
    return db.get_user_stats(user_id)

def get_recent_users(limit=10):
    return db.get_recent_users(limit)

def get_top_uploaders(limit=10):
    return db.get_top_uploaders(limit)

# Test the database
if __name__ == "__main__":
    print("🧪 Testing StudyBot AI Database...")
    print("✅ Database initialized successfully!")
    
    stats = db.get_total_stats()
    print(f"📊 Current Stats: {stats}")
    
    # Test weekly leaderboard
    weekly_lb = db.get_weekly_leaderboard(5)
    print(f"📈 Weekly Leaderboard: {len(weekly_lb)} users")
    
    print("🎯 Database is ready for StudyBot AI with Weekly Rewards!")